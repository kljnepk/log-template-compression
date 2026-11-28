"""C-VAC M10 R002: self-contained byte-exact JSONL lexical codec.
Research repair. Standard-library only. See protocol.md and FORMAT.md.
"""
from __future__ import annotations
import hashlib
import json
import lzma
import re
import zlib

MAX_INPUT = 4 * 1024 * 1024
MAX_PACK = 32 * 1024 * 1024
MAX_RECORDS = 100000
MAX_FIELDS = 64
MAX_LAYOUTS = 256
MAX_GROUPS = 4096
MAX_PARAMS = 64
MAGIC = b'CVACM10\x02'
BACKENDS = {'xz': 0, 'zlib': 1}
MODES = {'raw': 0, 'parent': 1, 'global': 2, 'partial': 3}
WS = b' \t\r\n'
TOKENS = re.compile(rb'(?:\b\d+\.\d+\.\d+\.\d+\b|\b[0-9a-fA-F]{8,}\b|\b\d+\b|/[A-Za-z0-9_./-]+)')

class CodecError(ValueError):
    pass

class Unsupported(CodecError):
    pass

def _u(v):
    if not isinstance(v, int) or not 0 <= v <= MAX_PACK:
        raise CodecError('integer outside format bound')
    out = bytearray()
    while v >= 128:
        out.append((v & 127) | 128); v >>= 7
    out.append(v)
    return bytes(out)

def _b(v):
    return _u(len(v)) + v

class _Reader:
    def __init__(self, data):
        self.data = data; self.pos = 0
    def take(self, n):
        if n < 0 or n > len(self.data) - self.pos:
            raise CodecError('truncated input')
        v = self.data[self.pos:self.pos+n]; self.pos += n
        return v
    def u(self, limit=MAX_PACK):
        start = self.pos; v = 0
        for shift in (0, 7, 14, 21):
            c = self.take(1)[0]; v |= (c & 127) << shift
            if not c & 128:
                if v > limit or self.data[start:self.pos] != _u(v):
                    raise CodecError('invalid/bound-exceeding integer')
                return v
        raise CodecError('oversized integer')
    def b(self, limit=MAX_PACK):
        return self.take(self.u(limit))
    def end(self):
        if self.pos != len(self.data):
            raise CodecError('trailing section bytes')

def _compress(data, backend):
    return lzma.compress(data, preset=6) if backend == 'xz' else zlib.compress(data, 9)

def _decompress(data, backend, expected):
    try:
        if backend == 'xz':
            obj = lzma.LZMADecompressor(memlimit=128 * 1024 * 1024)
            out = obj.decompress(data, max_length=expected+1)
            if not obj.eof or obj.unused_data:
                raise CodecError('incomplete or concatenated xz stream')
        else:
            obj = zlib.decompressobj()
            out = obj.decompress(data, expected+1)
            if not obj.eof or obj.unused_data or obj.unconsumed_tail:
                raise CodecError('incomplete or concatenated zlib stream')
    except (lzma.LZMAError, zlib.error, EOFError) as exc:
        raise CodecError('invalid compressed section') from exc
    if len(out) != expected:
        raise CodecError('uncompressed section length mismatch')
    return out

def _container(original, backend, mode, sections):
    if sum(map(len, sections)) > MAX_PACK:
        raise Unsupported('section budget exceeded')
    out = bytearray(MAGIC + bytes([BACKENDS[backend], MODES[mode]]))
    out += _u(len(original)) + hashlib.sha256(original).digest() + _u(len(sections))
    costs = []
    for section in sections:
        compressed = _compress(section, backend)
        framing = _u(len(section)) + _u(len(compressed))
        out += framing + compressed
        costs.append({'plain_bytes':len(section), 'compressed_bytes':len(compressed), 'length_framing_bytes':len(framing)})
    return bytes(out), costs

def _pack_values(vals):
    return _u(len(vals)) + b''.join(_b(v) for v in vals)

def _skip(row, i):
    while i < len(row) and row[i] in WS: i += 1
    return i

def _string_end(row, i):
    if i >= len(row) or row[i] != 34: raise Unsupported('expected JSON string')
    i += 1
    while i < len(row):
        if row[i] == 92: i += 2
        elif row[i] == 34: return i+1
        else: i += 1
    raise Unsupported('unterminated string')

def _value_end(row, i):
    if row[i] == 34: return _string_end(row, i)
    if row[i] in (91, 123):
        depth = 0
        while i < len(row):
            if row[i] == 34: i = _string_end(row, i); continue
            if row[i] in (91,123): depth += 1
            elif row[i] in (93,125):
                depth -= 1
                if depth == 0: return i+1
            i += 1
        raise Unsupported('unterminated compound value')
    j = i
    while j < len(row) and row[j] not in (44, 125): j += 1
    while j > i and row[j-1] in WS: j -= 1
    if j == i: raise Unsupported('empty value')
    return j

def _reject_constant(value):
    raise ValueError('non-JSON constant')

def _lexical_parent(data):
    if not data: raise Unsupported('empty input')
    rows = data.split(b'\n')
    rows = [v+b'\n' for v in rows[:-1]] + ([rows[-1]] if rows[-1] else [])
    if not rows or len(rows) > MAX_RECORDS: raise Unsupported('record bound')
    field_map = {}; fields = []; msg_ids = set()
    layout_map = {}; layouts = []; routes = []
    value_total = 0
    for row in rows:
        spans = []
        if row.strip(WS):
            try:
                obj = json.loads(row, parse_constant=_reject_constant)
            except (ValueError, UnicodeError, RecursionError) as exc:
                raise Unsupported('not supported UTF-8 JSONL') from exc
            if not isinstance(obj, dict): raise Unsupported('top-level value is not an object')
            i = _skip(row, 0)
            if row[i] != 123: raise Unsupported('non-object layout')
            i = _skip(row, i+1)
            while row[i] != 125:
                key_end = _string_end(row, i)
                key = json.loads(row[i:key_end])
                if key not in field_map:
                    if len(fields) >= MAX_FIELDS: raise Unsupported('field bound')
                    field_map[key] = len(fields); fields.append([])
                field_id = field_map[key]
                if key == 'msg': msg_ids.add(field_id)
                i = _skip(row, key_end)
                if row[i] != 58: raise Unsupported('missing colon')
                start = _skip(row, i+1); end = _value_end(row, start)
                fields[field_id].append(row[start:end]); spans.append((start,end,field_id))
                value_total += 1
                if len(spans) > MAX_FIELDS or value_total > MAX_RECORDS*MAX_FIELDS:
                    raise Unsupported('value count bound')
                i = _skip(row, end)
                if row[i] == 125: break
                if row[i] != 44: raise Unsupported('missing comma')
                i = _skip(row, i+1)
        lits=[]; ids=[]; pos=0
        for start,end,fid in spans:
            lits.append(row[pos:start]); ids.append(fid); pos=end
        lits.append(row[pos:])
        signature=(tuple(lits),tuple(ids))
        if signature not in layout_map:
            if len(layouts) >= MAX_LAYOUTS: raise Unsupported('layout bound')
            layout_map[signature]=len(layouts); layouts.append(signature)
        routes.append(layout_map[signature])
    meta=bytearray(_u(len(fields))+_u(len(layouts)))
    for lits,ids in layouts:
        meta += _u(len(ids))
        for lit,fid in zip(lits,ids): meta += _b(lit)+_u(fid)
        meta += _b(lits[-1])
    route_bytes=_u(len(routes))+b''.join(_u(v) for v in routes)
    return bytes(meta),route_bytes,fields,msg_ids,len(layouts)

def _template(value):
    if not value.startswith(b'"'): return None
    lits=[]; params=[]; pos=0
    for match in TOKENS.finditer(value):
        lits.append(value[pos:match.start()]); params.append(match.group()); pos=match.end()
        if len(params) > MAX_PARAMS: raise Unsupported('parameter bound')
    lits.append(value[pos:])
    return tuple(lits),params

def _pack_template(lits):
    return _u(len(lits)) + b''.join(_b(v) for v in lits)

def _child_field(values, mode, backend):
    groups={}; decomposed=[]
    for val in values:
        dec=_template(val); decomposed.append(dec)
        if dec is not None:
            signature,_=dec
            groups.setdefault(signature,[]).append(len(decomposed)-1)
            if len(groups)>MAX_GROUPS: raise Unsupported('message template group bound')
    promoted=set(); promoted_rows=0
    for sig,idxs in groups.items():
        if mode=='global': promoted.add(sig); continue
        if len(idxs)<20: continue
        lit_len=sum(map(len,sig))
        avg_len=sum(len(values[i]) for i in idxs)/len(idxs)
        if lit_len/max(avg_len,1)<0.18: continue
        raw=_pack_values([values[i] for i in idxs])
        params=[v for i in idxs for v in decomposed[i][1]]
        rep=_pack_template(sig)+_pack_values(params)
        if len(_compress(raw,backend))-len(_compress(rep,backend))>=8:
            promoted.add(sig)
    tmap={}; templates=[]
    for sig in groups:
        if sig in promoted: tmap[sig]=len(templates); templates.append(sig)
    out=bytearray(b'\x01'+_u(len(templates)))
    for sig in templates: out += _pack_template(sig)
    out += _u(len(values))
    for val,dec in zip(values,decomposed):
        if dec is None or dec[0] not in tmap:
            out += _u(0)+_b(val)
        else:
            sig,params=dec; out += _u(1+tmap[sig]); promoted_rows += 1
            for param in params: out += _b(param)
    return bytes(out),{'templates':len(templates),'promoted_values':promoted_rows,'raw_values':len(values)-promoted_rows}

def encode_with_info(data:bytes, backend='xz', mode='auto'):
    if not isinstance(data,bytes): raise TypeError('data must be bytes')
    if len(data)>MAX_INPUT: raise CodecError('input exceeds 4 MiB boundary')
    if backend not in BACKENDS: raise ValueError('backend must be xz or zlib')
    if mode not in (*MODES,'auto'): raise ValueError('invalid mode')
    raw,raw_cost=_container(data,backend,'raw',[data])
    candidates={'raw':raw}; costs={'raw':raw_cost}; child_info={}; reasons={}
    if mode!='raw':
        try:
            meta,routes,fields,msg_ids,nlayouts=_lexical_parent(data)
            wanted=('parent','global','partial') if mode=='auto' else (mode,)
            for variant in wanted:
                sections=[meta,routes]; stats=[]
                try:
                    for i,vals in enumerate(fields):
                        if variant in ('global','partial') and i in msg_ids:
                            section,st=_child_field(vals,variant,backend); stats.append({'field_id':i,**st})
                        else: section=b'\x00'+_pack_values(vals)
                        sections.append(section)
                    candidates[variant],costs[variant]=_container(data,backend,variant,sections)
                    child_info[variant]=stats
                except Unsupported as exc: reasons[variant]=str(exc)
        except (Unsupported,IndexError) as exc:
            reasons[mode]=str(exc)
    selected=min(candidates,key=lambda key:len(candidates[key])) if mode=='auto' else (mode if mode in candidates else 'raw')
    blob=candidates[selected]
    info={'format':'CVACM10-2','backend':backend,'requested_mode':mode,'selected_mode':selected,
          'input_bytes':len(data),'archive_bytes':len(blob),'raw_archive_bytes':len(raw),
          'candidate_archive_bytes':{key:len(value) for key,value in candidates.items()},
          'gain_vs_raw_archive_bytes':len(raw)-len(blob),'sections':costs[selected],
          'outer_header_bytes':len(blob)-sum(c['compressed_bytes']+c['length_framing_bytes'] for c in costs[selected]),
          'child':child_info.get(selected,[]),'fallback_reasons':reasons}
    return blob,info

def encode(data:bytes, backend='xz', mode='auto')->bytes:
    return encode_with_info(data,backend,mode)[0]

def _read_field(section, value_limit, byte_budget):
    rd=_Reader(section); kind=rd.take(1)[0]; vals=[]; decoded_bytes=0
    if kind==0:
        count=rd.u(value_limit)
        for _ in range(count):
            value=rd.b(MAX_INPUT); decoded_bytes += len(value)
            if decoded_bytes>byte_budget: raise CodecError('field output budget')
            vals.append(value)
    elif kind==1:
        nt=rd.u(MAX_GROUPS); templates=[]
        for _ in range(nt):
            nl=rd.u(MAX_PARAMS+1)
            if not nl: raise CodecError('empty template')
            templates.append([rd.b(MAX_INPUT) for _ in range(nl)])
        count=rd.u(value_limit)
        for _ in range(count):
            route=rd.u(nt)
            if route==0: value=rd.b(MAX_INPUT)
            else:
                lits=templates[route-1]; pieces=[lits[0]]; size=len(lits[0])
                for lit in lits[1:]:
                    param=rd.b(MAX_INPUT); size += len(param)+len(lit)
                    if size>byte_budget: raise CodecError('message output budget')
                    pieces.extend((param,lit))
                value=b''.join(pieces)
            decoded_bytes += len(value)
            if decoded_bytes>byte_budget: raise CodecError('field output budget')
            vals.append(value)
    else: raise CodecError('unknown field representation')
    rd.end(); return vals

def decode(blob:bytes)->bytes:
    if not isinstance(blob,bytes): raise TypeError('blob must be bytes')
    if len(blob)>MAX_PACK: raise CodecError('archive byte budget')
    rd=_Reader(blob)
    if rd.take(len(MAGIC))!=MAGIC: raise CodecError('bad magic/version')
    backend_id,mode_id=rd.take(2)
    if backend_id not in (0,1) or mode_id not in MODES.values(): raise CodecError('bad backend/mode')
    backend='xz' if backend_id==0 else 'zlib'
    original_len=rd.u(MAX_INPUT); digest=rd.take(32); ns=rd.u(MAX_FIELDS+2)
    if ns<1 or (mode_id==0 and ns!=1) or (mode_id!=0 and ns<2): raise CodecError('section count')
    sections=[]; total=0
    for _ in range(ns):
        plain_len=rd.u(MAX_PACK); compressed_len=rd.u(MAX_PACK); total+=plain_len
        if mode_id==0 and plain_len!=original_len: raise CodecError('raw section length mismatch')
        if total>MAX_PACK: raise CodecError('aggregate section budget')
        sections.append(_decompress(rd.take(compressed_len),backend,plain_len))
    rd.end()
    if mode_id==0: result=sections[0]
    else:
        mr=_Reader(sections[0]); nf=mr.u(MAX_FIELDS); nl=mr.u(MAX_LAYOUTS)
        if nf!=ns-2 or not nl: raise CodecError('field/layout count')
        layouts=[]
        for _ in range(nl):
            slots=mr.u(MAX_FIELDS); lits=[]; ids=[]
            for _ in range(slots):
                lits.append(mr.b(MAX_INPUT)); fid=mr.u(MAX_FIELDS)
                if fid>=nf: raise CodecError('bad field id')
                ids.append(fid)
            lits.append(mr.b(MAX_INPUT)); layouts.append((lits,ids))
        mr.end()
        rr=_Reader(sections[1]); count=rr.u(MAX_RECORDS); routes=[]; needed=[0]*nf
        for _ in range(count):
            lid=rr.u(MAX_LAYOUTS)
            if lid>=nl: raise CodecError('bad layout id')
            routes.append(lid)
            for fid in layouts[lid][1]: needed[fid]+=1
        rr.end()
        fields=[]; field_budget=original_len
        for i,section in enumerate(sections[2:]):
            if mode_id==1 and section[:1]!=b'\x00': raise CodecError('parent field must be raw lexical values')
            values=_read_field(section,needed[i],field_budget)
            field_budget-=sum(map(len,values))
            fields.append(values)
        if any(len(fields[i])!=needed[i] for i in range(nf)): raise CodecError('field value count mismatch')
        positions=[0]*nf; out=bytearray()
        def append(value):
            if len(out)+len(value)>original_len: raise CodecError('output exceeds original length')
            out.extend(value)
        for lid in routes:
            lits,ids=layouts[lid]
            for lit,fid in zip(lits,ids):
                append(lit); append(fields[fid][positions[fid]]); positions[fid]+=1
            append(lits[-1])
        result=bytes(out)
    if len(result)!=original_len or hashlib.sha256(result).digest()!=digest:
        raise CodecError('original length/SHA-256 mismatch')
    return result
