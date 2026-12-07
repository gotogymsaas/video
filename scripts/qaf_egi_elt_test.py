"""Matched 2-of-3 ELT update budget on actual material pairs, separate probe/test."""
import argparse,json,sys,time,hashlib
from pathlib import Path
import numpy as np

def main():
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--elt-dir',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    sys.path.insert(0,str(a.elt_dir));from elt_wisdom import quadratic_boundary,choose
    d=np.load(a.data,allow_pickle=False);X=d['train_params'];T=d['test_params'];Y=d['train_rgb'].mean((1,2));V=d['test_rgb'].mean((1,2))
    M=np.eye(3)+.4*np.ones((3,3));rows=[];maxerr=0.
    for seed in range(10):
        rng=np.random.default_rng(seed);ids=rng.permutation(len(X));train,probe=ids[:128],ids[128:]
        mu=X[train].mean(0);sd=X[train].std(0);F=lambda z:np.column_stack([np.ones(len(z)),(z-mu)/sd]);x,pp,t=F(X[train]),F(X[probe]),F(T);y,q=Y[train],Y[probe]
        def loss(f,g,w):
            r=f@w-g;return float(np.sum((r@M)*r)/len(f))
        for mode in ['fixed','independent','boundary']:
            w=np.zeros((7,3));count=0;start=time.perf_counter()
            for step in range(60):
                grad=2*x.T@(x@w-y)@M/len(x);D=np.zeros((3,7,3))
                for i in range(3):D[i,:,i]=-.035*grad[:,i]
                l,j=quadratic_boundary(pp,q,w,D,M)
                if mode=='fixed': act=np.array([int(i in (step%3,(step+1)%3)) for i in range(3)])
                else: act,_,_=choose(l,j if mode=='boundary' else np.zeros_like(j),2)
                delta=np.einsum('i,ijk->jk',act,D);maxerr=max(maxerr,abs(loss(pp,q,w+delta)-loss(pp,q,w)-float(act@l+act@j@act)));w+=delta;count+=int(act.sum())
            rows.append({'seed':seed,'method':mode,'test_weighted_mse':loss(t,V,w),'seconds':time.perf_counter()-start,'selected_updates':count})
        start=time.perf_counter();w=np.linalg.solve(x.T@x+.01*np.eye(7),x.T@y)
        rows.append({'seed':seed,'method':'closed_form_ridge','test_weighted_mse':loss(t,V,w),'seconds':time.perf_counter()-start,'selected_updates':None})
    summary={m:{'mean_test_weighted_mse':float(np.mean([r['test_weighted_mse'] for r in rows if r['method']==m])),'median_seconds':float(np.median([r['seconds'] for r in rows if r['method']==m]))} for m in ['fixed','independent','boundary','closed_form_ridge']}
    doc={'scope':'actual previous synthetic material training pairs; RGB scene mean regression, not cinema','data_sha256':hashlib.sha256(a.data.read_bytes()).hexdigest(),'elt_source_sha256':hashlib.sha256((a.elt_dir/'elt_wisdom.py').read_bytes()).hexdigest(),'train':128,'probe':64,'test':64,'seeds':10,'steps':60,'max_updates_per_step':2,'summary':summary,'max_boundary_error':maxerr,'rows':rows,'gpu':False,'cinematic_quality':False}
    a.out.write_text(json.dumps(doc,indent=2)+'\n');print(json.dumps({k:v for k,v in doc.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
