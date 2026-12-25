"""Single-bus, fixed-phase models for the supplied JSON instances."""
import math


def arr(case, kbps):
    """Convert durations to integer bit times. Return (period, deadline, width)."""
    header = {11: 55, 29: 80}[case["bits"]]
    return [(row["period_ms"] * kbps, row["deadline_us"] * kbps // 1000,
             header + 10 * row["payload_bytes"]) for row in case["rows"]]


def build(cp,arr,h,mode):
    model=cp.CpModel()
    x=[model.new_int_var(0,d-c,f'x{i}') for i,(t,d,c) in enumerate(arr)]
    if mode=='ordered':
        for i,job in enumerate(arr):
            for j in range(i):
                if arr[j]==job:model.add(x[i]-x[j]>=job[2])
    intervals=[model.new_fixed_size_interval_var(x[i]+r,c,'') for i,(t,d,c) in enumerate(arr) for r in range(0,h,t)]
    model.add_no_overlap(intervals)
    return model,x


def mip(cp,env,jobs,mode,log=None):
    """Non-overlap is equivalent to separating all differences modulo gcd."""
    m=env.createModel('bus')
    if log: m.setLogFile(str(log))
    else: m.setParam('Logging',0)
    m.setParam('Threads',1)
    x=[m.addVar(lb=0,ub=d-w,vtype=cp.COPT.INTEGER,name=f'x{i}') for i,(t,d,w) in enumerate(jobs)]
    for i,(t,d,w) in enumerate(jobs):
        assert w<=d<=t
        for j in range(i):
            s,e,v=jobs[j]
            assert v==w
            if mode=='ordered' and jobs[j]==jobs[i]:
                m.addConstr(x[i]-x[j]>=w)
                continue
            g=math.gcd(t,s)
            # First frame start difference ranges from -(e-w) through d-w.
            lo=(-(e-w)+w)//g
            hi=(d-w-w)//g
            z=m.addVar(lb=lo,ub=hi,vtype=cp.COPT.INTEGER,name=f'z{i}_{j}')
            m.addBoundConstr(x[i]-x[j]-g*z,lb=w,ub=g-w)
    return m,x
