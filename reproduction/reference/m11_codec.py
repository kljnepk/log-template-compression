"""M11 R005: schema-independent lexical JSON string-value factoring.
Research extension, no novelty claim. Exact frozen M10 helpers are a dependency.
Only original raw bytes and a complete archive are encoder/decoder inputs.
"""
from __future__ import annotations
import hashlib
import importlib.util
import re
import struct
from pathlib import Path

_M10_HASH='a4f08522028f8cd1bbca66df4308acf749825bf2b9ee2fd9b29ff5753946cf2c'
_M10_PATH=Path(__file__).with_name('m10_codec.py')
if hashlib.sha256(_M10_PATH.read_bytes()).hexdigest()!=_M10_HASH:
    raise ImportError('Frozen M10 helper source hash mismatch')
_spec=importlib.util.spec_from_file_location('_cvac_m11_frozen_m10',_M10_PATH)
_m10=importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m10)

MAX_INPUT=4*1024*1024
MAX_PACK=16*1024*1024
MAX_DEPTH=64
MAX_LEAVES=100000
MAX_FIELDS_TOTAL=100000
MAX_FIELDS_OBJECT=4096
MAGIC=b'CVACM11!'
HEADER=struct.Struct('>8sBBI32sB')
SECTION=struct.Struct('>II')
MODES={'raw':0,'plain':1,'template':2}
WS=b' \t\r\n'
HEX=b'0123456789abcdefABCDEF'
NUMBER=re.compile(rb'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?')

class CodecError(ValueError):
    pass

class Unsupported(CodecError):
    pass

class _LexicalJSON:
    def __init__(self,data):
        self.data=data;self.i=0;self.spans=[];self.fields=0;self.max_depth=0;self.documents=0
    def ws(self):
        while self.i<len(self.data) and self.data[self.i] in WS:self.i+=1
    def string(self,extract):
        start=self.i
        if self.i>=len(self.data) or self.data[self.i]!=34:raise Unsupported('expected JSON string')
        self.i+=1
        while self.i<len(self.data):
            c=self.data[self.i]
            if c==34:
                self.i+=1
                if extract:
                    if len(self.spans)>=MAX_LEAVES:raise Unsupported('string-value count bound')
                    self.spans.append((start,self.i))
                return
            if c<32:raise Unsupported('unescaped string control byte')
            if c==92:
                self.i+=1
                if self.i>=len(self.data):raise Unsupported('truncated string escape')
                escaped=self.data[self.i]
                if escaped==117:
                    digits=self.data[self.i+1:self.i+5]
                    if len(digits)!=4 or any(v not in HEX for v in digits):raise Unsupported('invalid unicode escape')
                    self.i+=5
                elif escaped in b'"\\/bfnrt':self.i+=1
                else:raise Unsupported('invalid string escape')
            else:self.i+=1
        raise Unsupported('unterminated JSON string')
    def value(self,depth):
        if depth>MAX_DEPTH:raise Unsupported('JSON depth bound')
        self.max_depth=max(self.max_depth,depth)
        self.ws()
        if self.i>=len(self.data):raise Unsupported('missing JSON value')
        c=self.data[self.i]
        if c==34:self.string(True);return
        if c==123:
            self.i+=1;self.ws();members=0
            if self.i<len(self.data) and self.data[self.i]==125:self.i+=1;return
            while True:
                members+=1;self.fields+=1
                if members>MAX_FIELDS_OBJECT or self.fields>MAX_FIELDS_TOTAL:raise Unsupported('JSON member count bound')
                self.ws();self.string(False);self.ws()
                if self.i>=len(self.data) or self.data[self.i]!=58:raise Unsupported('missing JSON colon')
                self.i+=1;self.value(depth+1);self.ws()
                if self.i>=len(self.data):raise Unsupported('unterminated JSON object')
                c=self.data[self.i];self.i+=1
                if c==125:return
                if c!=44:raise Unsupported('missing JSON object comma')
        if c==91:
            self.i+=1;self.ws()
            if self.i<len(self.data) and self.data[self.i]==93:self.i+=1;return
            while True:
                self.value(depth+1);self.ws()
                if self.i>=len(self.data):raise Unsupported('unterminated JSON array')
                c=self.data[self.i];self.i+=1
                if c==93:return
                if c!=44:raise Unsupported('missing JSON array comma')
        for literal in (b'true',b'false',b'null'):
            if self.data.startswith(literal,self.i):self.i+=len(literal);return
        match=NUMBER.match(self.data,self.i)
        if match is None:raise Unsupported('invalid JSON value')
        self.i=match.end()
    def parse(self):
        try:self.data.decode('utf-8','strict')
        except UnicodeError as exc:raise Unsupported('not UTF-8 JSON') from exc
        self.ws()
        if self.i==len(self.data):raise Unsupported('no JSON document')
        while True:
            self.value(0);self.documents+=1
            if self.i==len(self.data):break
            before=self.i;self.ws()
            if self.i==len(self.data):break
            if self.i==before:raise Unsupported('JSON documents require whitespace separator')
        return self.spans
    def metrics(self,complete):
        return {'parse_complete':complete,'leaf_count':len(self.spans),'extracted_count':len(self.spans),
                'object_member_count':self.fields,'max_depth_observed':self.max_depth,'document_count':self.documents}

def _extract(data):
    parser=_LexicalJSON(data)
    try:spans=parser.parse()
    except Unsupported as exc:
        exc.metrics=parser.metrics(False);raise
    literals=[];values=[];pos=0
    for start,end in spans:
        literals.append(data[pos:start]);values.append(data[start:end]);pos=end
    literals.append(data[pos:])
    skeleton=_m10._pack_values(literals)
    return skeleton,values,parser.metrics(True)

def _archive(data,mode,sections):
    if sum(map(len,sections))>MAX_PACK:raise Unsupported('section budget')
    output=bytearray(HEADER.pack(MAGIC,1,MODES[mode],len(data),hashlib.sha256(data).digest(),len(sections)))
    details=[]
    for part in sections:
        compressed=_m10._compress(part,'xz')
        output+=SECTION.pack(len(part),len(compressed))+compressed
        details.append({'plain_bytes':len(part),'compressed_bytes':len(compressed),'framing_bytes':SECTION.size})
    return bytes(output),details

def _template_values(values):
    """Bounded first-seen global templates; unsupported individual values stay raw.
    Uses the unchanged M10 tokenizer and exact M10 typed field wire format.
    """
    templates=[];template_ids={};routes=[];skipped_params=0;skipped_groups=0
    promoted=0
    for value in values:
        try:decomposition=_m10._template(value)
        except _m10.Unsupported as exc:
            if str(exc)!='parameter bound':raise
            skipped_params+=1;routes.append((0,value));continue
        if decomposition is None:
            routes.append((0,value));continue
        signature,params=decomposition
        if signature not in template_ids:
            if len(templates)>=_m10.MAX_GROUPS:
                skipped_groups+=1;routes.append((0,value));continue
            template_ids[signature]=len(templates);templates.append(signature)
        routes.append((1+template_ids[signature],params));promoted+=1
    encoded=bytearray(b'\x01'+_m10._u(len(templates)))
    for signature in templates:encoded+=_m10._pack_template(signature)
    encoded+=_m10._u(len(values))
    for route,payload in routes:
        encoded+=_m10._u(route)
        if route==0:encoded+=_m10._b(payload)
        else:
            for param in payload:encoded+=_m10._b(param)
    stats={'templates':len(templates),'promoted_values':promoted,'raw_values':len(values)-promoted,
           'skipped_param_bound':skipped_params,'skipped_group_bound':skipped_groups}
    return bytes(encoded),stats

def encode_with_info(data:bytes,backend='xz',mode='auto'):
    if not isinstance(data,bytes):raise TypeError('bytes required')
    if len(data)>MAX_INPUT:raise CodecError('input exceeds 4 MiB')
    if backend!='xz':raise ValueError('R005 supports xz preset 6 only')
    if mode not in (*MODES,'auto'):raise ValueError('unknown mode')
    raw,raw_details=_archive(data,'raw',[data])
    candidates={'raw':raw};details={'raw':raw_details};reasons={};child={}
    metrics={'parse_complete':None,'leaf_count':None,'extracted_count':0,'object_member_count':None,'max_depth_observed':None,'document_count':None}
    if mode!='raw':
        try:
            skeleton,values,metrics=_extract(data)
            if mode in ('plain','auto'):
                candidates['plain'],details['plain']=_archive(data,'plain',[skeleton,b'\x00'+_m10._pack_values(values)])
            if mode in ('template','auto'):
                try:
                    encoded,child=_template_values(values)
                    candidates['template'],details['template']=_archive(data,'template',[skeleton,encoded])
                except _m10.Unsupported as exc:reasons['template']=str(exc)
        except Unsupported as exc:
            reasons['extraction']=str(exc);metrics=getattr(exc,'metrics',metrics)
    selected=min(candidates,key=lambda key:len(candidates[key])) if mode=='auto' else (mode if mode in candidates else 'raw')
    blob=candidates[selected]
    info={'format':'CVACM11-1','backend':'xz','preset':6,'requested_mode':mode,'selected_mode':selected,
          'input_bytes':len(data),'archive_bytes':len(blob),'raw_archive_bytes':len(raw),
          'candidate_archive_bytes':{key:len(value) for key,value in candidates.items()},
          'gain_vs_raw_archive_bytes':len(raw)-len(blob),'outer_header_bytes':HEADER.size,
          'sections':details[selected],'fallback_reasons':reasons,'child':child,**metrics,
          'helper_sha256':_M10_HASH,'key_names_used_for_selection':False,
          'template_count':child.get('templates',0),'skipped_param_bound':child.get('skipped_param_bound',0),
          'skipped_group_bound':child.get('skipped_group_bound',0)}
    return blob,info

def encode(data:bytes,backend='xz',mode='auto')->bytes:
    return encode_with_info(data,backend,mode)[0]

def decode(blob:bytes)->bytes:
    if not isinstance(blob,bytes):raise TypeError('bytes required')
    if len(blob)<HEADER.size or len(blob)>MAX_PACK+1024*1024:raise CodecError('archive size bound')
    magic,version,mode,size,digest,count=HEADER.unpack(blob[:HEADER.size])
    if magic!=MAGIC or version!=1 or mode not in MODES.values():raise CodecError('invalid header')
    if size>MAX_INPUT or count!=(1 if mode==0 else 2):raise CodecError('declared size/section bound')
    pos=HEADER.size;parts=[];total=0
    for _ in range(count):
        if pos+SECTION.size>len(blob):raise CodecError('truncated section header')
        plain_len,comp_len=SECTION.unpack(blob[pos:pos+SECTION.size]);pos+=SECTION.size
        total+=plain_len
        if total>MAX_PACK or comp_len>MAX_PACK or pos+comp_len>len(blob):raise CodecError('section size bound')
        if mode==0 and plain_len!=size:raise CodecError('raw length mismatch')
        try:part=_m10._decompress(blob[pos:pos+comp_len],'xz',plain_len)
        except _m10.CodecError as exc:raise CodecError(str(exc)) from exc
        pos+=comp_len;parts.append(part)
    if pos!=len(blob):raise CodecError('trailing archive data')
    if mode==0:result=parts[0]
    else:
        try:
            reader=_m10._Reader(parts[0]);n_literals=reader.u(MAX_LEAVES+1)
            if n_literals<1:raise CodecError('skeleton requires final literal')
            literals=[];literal_size=0
            for _ in range(n_literals):
                item=reader.b(MAX_INPUT);literal_size+=len(item)
                if literal_size>size:raise CodecError('skeleton output budget')
                literals.append(item)
            reader.end()
            if parts[1][:1]!=(b'\x00' if mode==1 else b'\x01'):raise CodecError('value representation mismatch')
            values=_m10._read_field(parts[1],n_literals-1,size-literal_size)
            if len(values)!=n_literals-1:raise CodecError('value count mismatch')
        except _m10.CodecError as exc:raise CodecError(str(exc)) from exc
        out=bytearray()
        for literal,value in zip(literals,values):out.extend(literal);out.extend(value)
        out.extend(literals[-1]);result=bytes(out)
    if len(result)!=size or hashlib.sha256(result).digest()!=digest:raise CodecError('original length/SHA mismatch')
    return result
