"""macOS, read-only sampling. Usage: python3 monitor.py"""
import subprocess as sp, re, json, time, pathlib, sys

def read(*args):
    return sp.check_output(args,text=True)

import ctypes as ct
lib=ct.CDLL('/usr/lib/libSystem.B.dylib')
def ticks():
    a=(ct.c_uint*4)()
    size=ct.c_uint(4)
    assert lib.host_statistics(lib.mach_host_self(),3,a,ct.byref(size))==0
    return list(a)
last=ticks()

def sample():
    global last
    now=ticks()
    delta=[(a-b)%2**32 for a,b in zip(now,last)]
    last=now
    row={'ts':time.time(),'cpu':round(100*(1-delta[2]/sum(delta)),2) if sum(delta) else None}
    ps=read('ps','-Aco','pcpu,rss,comm').splitlines()[1:]
    for name in ('ollama','Codex','iTerm2','Python','clang'):
        group=[s.split(None,2) for s in ps if len(s.split(None,2))==3 and s.split(None,2)[2].lower().startswith(('ollama','llama-server') if name=='ollama' else name.lower())]
        row[name]=[round(sum(float(p[0]) for p in group),2),round(sum(int(p[1]) for p in group)/1024,2)]
    stats=read('sysctl','-n','kern.memorystatus_vm_pressure_level','vm.swapusage').splitlines()
    row['pressure']=int(stats[0])
    row['swap_MiB']=float(re.search(r'used =\s*([\d.]+)M',stats[1])[1])
    gpu=read('ioreg','-r','-c','AGXAccelerator','-d','1')
    m=re.search(r'"Device Utilization %"\s*=\s*(\d+)',gpu)
    row['gpu']=int(m[1]) if m else None
    vm=read('vm_stat')
    page=int(re.search(r'page size of (\d+)',vm)[1])
    for k in ['Pages wired down','Pages occupied by compressor','Anonymous pages','Pages free','File-backed pages','Pages purgeable','Swapouts']:
        row[k]=round(int(re.search(k+r':\s+(\d+)',vm)[1])*page/2**30,4)
    row['ram_est_GiB']=round(sum(row[k] for k in ('Pages wired down','Pages occupied by compressor','Anonymous pages'))-row['Pages purgeable'],3)
    return row

if __name__=='__main__':
    if len(sys.argv)==1:
        print(sample())
    else:
        run=pathlib.Path(sys.argv[1])
        with (run/'resources.jsonl').open('a') as f:
            while not (run/'finished').exists():
                t=time.monotonic()
                print(json.dumps(sample()),file=f,flush=True)
                time.sleep(max(0,1-(time.monotonic()-t)))
