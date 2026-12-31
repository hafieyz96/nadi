"""Gets the model that recognises sung words, and makes it small. Run by the build: python words/make.py <folder>

It is Whisper base by OpenAI (MIT licence), as exported by sherpa-onnx (Apache licence 2.0). engine/words.py says what it is used for."""
import hashlib,shutil,sys,tarfile,urllib.request
from pathlib import Path
import numpy as np,onnx
from onnx import TensorProto,helper,numpy_helper

URL='https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-base.tar.bz2'
SHA256='911b2083efd7c0dca2ac3b358b75222660dc09fb716d64fbfc417ba6c99ff3de'
TABLE='textDecoder.token_embedding.weight'

def shrink(model):
    """The table of all tokens is used at both ends and is most of the file: 8 bits per number are enough for it.
    The outcome becomes one number per token of a text that is given, not one for each of the 51865 there are."""
    g=model.graph;by={o:n for n in g.node for o in n.output};node=helper.make_node
    table=next(i for i in g.initializer if i.name==TABLE);w=numpy_helper.to_array(table)
    size=np.maximum(np.abs(w).max(1),1e-9)/127;small=np.clip(np.round(w/size[:,None]),-127,127).astype(np.int8)
    g.initializer.remove(table)
    g.initializer.extend([numpy_helper.from_array(small.T.copy(),'table'),numpy_helper.from_array(size.astype(np.float32),'table_size')])
    same=next(n for n in g.node if n.op_type=='Identity' and n.input[0]==TABLE)
    start=next(n for n in g.node if n.op_type=='Gather' and n.input[0]==TABLE)
    times=next(n for n in g.node if n.op_type=='MatMul' and n.input[0]==same.output[0]);turned=by[times.input[1]]
    end=next(n for n in g.node if 'logits' in n.output)
    assert turned.op_type=='Transpose' and by[end.input[0]].input[0]==times.output[0]
    gone=[same,start,times,turned,by[end.input[0]],end]
    head=[node('Gather',['table','tokens'],['t1'],axis=1),node('Transpose',['t1'],['t2'],perm=[1,2,0]),node('Cast',['t2'],['t3'],to=1),
        node('Gather',['table_size','tokens'],['t4'],axis=0),node('Unsqueeze',['t4','last'],['t5']),node('Mul',['t3','t5'],[start.output[0]])]
    tail=[node('DynamicQuantizeLinear',[turned.input[0]],['x1','x2','x3']),node('MatMulInteger',['x1','table','x3'],['x4']),node('Cast',['x4'],['x5'],to=1),
        node('Mul',['x5','x2'],['x6']),node('Mul',['x6','table_size'],['x7']),node('LogSoftmax',['x7'],['x8'],axis=-1),
        node('Unsqueeze',['targets','last'],['x9']),node('GatherElements',['x8','x9'],['x10'],axis=2),node('Squeeze',['x10','last'],['score'])]
    g.initializer.append(numpy_helper.from_array(np.array([-1],np.int64),'last'))
    # Eight parts of the model follow the voice word by word (OpenAI names them for each model). Where they look tells when a word is sung.
    cross=[n.output[0] for n in g.node if n.op_type=='Softmax'][1::2];assert len(cross)==6
    for layer,heads in ((3,[1]),(4,[2,3,7]),(5,[1,2,4,6])):
        g.initializer.append(numpy_helper.from_array(np.array(heads,np.int64),'heads%d'%layer))
        tail.append(node('Gather',[cross[layer],'heads%d'%layer],['look%d'%layer],axis=1))
    tail.append(node('Concat',['look3','look4','look5'],['look'],axis=1))
    kept=[n for n in g.node if not any(n is x for x in gone)];del g.node[:];g.node.extend([*head,*kept,*tail])
    g.input.append(helper.make_tensor_value_info('targets',TensorProto.INT64,['n_audio','n_tokens']))
    del g.output[:];g.output.append(helper.make_tensor_value_info('score',TensorProto.FLOAT,['n_audio','n_tokens']))
    g.output.append(helper.make_tensor_value_info('look',TensorProto.FLOAT,['n_audio',8,'n_tokens','n_frames']))
    # The memory for a text need not hold the 448 tokens of a long one.
    for i in g.input:
        if 'cache' in i.name:i.type.tensor_type.shape.dim[2].dim_param='n_room'
    del g.value_info[:]
    onnx.checker.check_model(model);return model

if __name__=='__main__':
    to=Path(sys.argv[1]);to.mkdir(parents=True,exist_ok=True)
    pack=Path(sys.argv[2]) if len(sys.argv)>2 else to/'whisper.tar.bz2'
    if not pack.exists():urllib.request.urlretrieve(URL,pack)
    if hashlib.sha256(pack.read_bytes()).hexdigest()!=SHA256:raise SystemExit('This is not the model that Nadi knows')
    with tarfile.open(pack) as t:
        for member in t:
            for name,out in (('base-encoder.int8.onnx','hear.onnx'),('base-decoder.int8.onnx','words.onnx'),('base-tokens.txt','tokens.txt')):
                if member.name.endswith('/'+name):
                    with t.extractfile(member) as a,open(to/out,'wb') as b:shutil.copyfileobj(a,b)
    onnx.save(shrink(onnx.load(to/'words.onnx')),to/'words.onnx')
    if len(sys.argv)<3:pack.unlink()
    print({p.name:p.stat().st_size for p in to.iterdir()})
