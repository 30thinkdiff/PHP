"""Reproducible, incremental figures, Wilson intervals and paired holdout effects."""
import csv,itertools,math,json,statistics,shutil
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from collections import Counter, defaultdict
from boundary_scene import ROOT,save,read,require
from boundary_plan import SIZES

def wilson(k,n):
    if not n:return (0.,1.)
    p=k/n; z=1.959964
    m=(p+z*z/(2*n))/(1+z*z/n)
    h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return max(0,m-h),min(1,m+h)

def frac(k,n):
    if not n:return '—'
    lo,hi=wilson(k,n)
    return f'{k}/{n} [{100*lo:.0f},{100*hi:.0f}]'

def group(rows,keys):
    out=defaultdict(list)
    for r in rows:out[tuple(r[k] for k in keys.split())].append(r)
    return sorted(out.items())

def stats(s):
    n=len(s); first=[r for r in s if r['first']]
    both=sum(r['second'] for r in first)
    aligned=[r for r in first if r['aligned2']]
    acc=lambda k:sum(r[k] for r in s)
    return [frac(len(first),n),frac(both,len(first)) if len(s[0]['seq'])>1 else '—',
            str(len(aligned)) if len(s[0]['seq'])>1 else '—',
            frac(sum(r['second'] for r in aligned),len(aligned)),
            frac(acc('success'),n),str(acc('goal')),str(acc('triggered'))]

def pairs(rows):
    lines=[]
    for (seq,gap),g in group(rows,'seq gap'):
        joint=Counter()
        details=[]
        for (seed,),s in group(g,'seed'):
            const,alt=sorted(s,key=lambda r:r['arm']=='alternative')
            require(const['arm']=='constant' and alt['arm']=='alternative' and const['mesh']==alt['mesh'],'pair mismatch')
            joint[int(const['success']),int(alt['success'])]+=1
            details.append(f"{seed} {int(const['success'])}→{int(alt['success'])}")
        w=joint[0,1];l=joint[1,0];m=w+l
        p=min(1,2*sum(math.comb(m,i) for i in range(min(w,l)+1))/2**m)
        lines.append(f"- {seq} 净距 {gap} m，固定 {const['mode']} 对比 {alt['mode']}。分配到替代指令后由未完成转为完成 {w} 对，反向 {l} 对，净差 {(w-l)/len(details):+.1%}，配对精确双侧 p={p:.3f}。"+'，'.join(details)+'。')
        if w>l:
            lines.append('  观察到有利变化，仍需核查进场差异、实际切档和重复性。优先复核这条简单切换规则。')
        elif w==l:
            lines.append('  本次独立配对无净增益。不能据此证明所有指令等效。')
        else:lines.append('  本轮替代策略较差，未复现改善。')
    return lines

def charts(out,rows):
    fig,axs=plt.subplots(2,2,figsize=(12,7.5),layout='constrained')
    for ax,(phases,key,title) in zip(axs.flat,[(('P1',),'seq dist','Single | local clearance'),
          (('E1','FINE'),'gap','AA | overall vs net gap (m)'),
          (('E1','E2'),'seq','Gap 3 m | second given first'),
          (('E4',),'mode','Switch screen | overall by sequence and gap')]):
        ss=[r for r in rows if r['phase'] in phases and (key!='seq' or r['gap']==3)]
        ax.set_title(title,loc='left',weight='bold')
        if not ss: ax.axis('off');continue
        xs=sorted(set(tuple(r[k] for k in key.split()) for r in ss))
        for j,(label,g) in enumerate(group(ss,'seq gap' if key=='mode' else 'mode')):
            xx=[];yy=[];ci=[]
            for i,a in enumerate(xs):
                s=[r for r in g if tuple(r[k] for k in key.split())==a]
                if key=='seq': s=[r for r in s if r['first']]
                if not s:continue
                n=len(s)
                k=sum(r[{'seq':'second','seq dist':'first'}.get(key,'success')] for r in s)
                l,h=wilson(k,n)
                xx.append((a[0] if key=='gap' else i)+(j-.5)*(.05 if key=='gap' else .15))
                yy.append(k/n)
                ci.append((max(0,k/n-l),max(0,h-k/n)))
            if xx:ax.errorbar(xx,yy,yerr=np.array(ci).T,fmt='o-' if key=='gap' else 'o',
                color=['#00766c','#bf5727'][j],capsize=3,label=' '.join(map(str,label)))
        ax.set_xticks([a[0] for a in xs] if key=='gap' else range(len(xs)),[' '.join(map(str,a)) for a in xs])
        ax.set_ylim(-.07,1.07);ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('PHP | measured proportions and 95% Wilson intervals',weight='bold',fontsize=15)
    fig.savefig(out/'performance.png',dpi=120);plt.close(fig)

def trajectory(out,rows):
    # First success and first non-success, in chronological order; no ranking by appearance.
    select=[]
    for g in [[r for r in rows if r['phase']=='P3'],[r for r in rows if r['phase']=='E4'],
              [r for r in rows if len(r['seq'])==2],rows]:
        for flag in (True,False):
            item=next((r for r in g if r['success']==flag),None)
            if item and item not in select:select.append(item)
        if len(select)>=2:break
    select=select[:2]
    fig,axs=plt.subplots(5,len(select),figsize=(12,10),squeeze=False,layout='constrained')
    for j,r in enumerate(select):
        t,x,y,z,yaw,tilt,v,foot,touch=np.array(read(ROOT/'runs'/r['run']/'boundary.json')['trace']).T
        ax=axs[:,j]
        ax[0].plot(x,y,color='#14736f')
        ax[0].set(title=r['run']+' / '+r['reason'],ylabel='Y (m)',xlabel='X (m)',xlim=(-.3,r['goal']+1.5),ylim=(-3,3))
        for ev in r['events']:
            ax[0].add_patch(plt.Rectangle((ev['lo'],ev['y0']-.75),1,1.5,color='#b8c5d2',alpha=.7))
        ax[0].axvline(r['goal'],color='#957341',ls=':')
        ax[1].plot(t,z,label='pelvis z (m)');ax[1].plot(t,v,label='speed (m/s)')
        ax[2].plot(t,yaw,label='yaw (deg)');ax[2].plot(t,tilt,label='tilt (deg)')
        ax[3].step(t,foot,label='foot support',where='post')
        ax[3].step(t,(touch>0)+1.2,label='obstacle contact',where='post')
        for ev in r['events']:
            if ev['entry']:
                for ar in ax[1:]:ar.axvline(ev['entry']['t'],c='gray',alpha=.6,ls=':')
        cs=r['actual']+[[r['duration'],r['actual'][-1][1]]]
        ax[4].step(*zip(*cs),where='post',color='#14736f',label='command code')
        ax[4].set(xlabel='Time (s)',yticks=[0,1,6])
        for ar in ax[1:]:
            ar.set_xlim(0,min(r['duration'],r['goal_state']['t']+2 if r['goal_state'] else r['duration']))
            ar.legend(loc='upper right',fontsize=8,ncol=2)
        for ar in ax:ar.grid(alpha=.2)
    fig.savefig(out/'trajectory.png',dpi=110);plt.close(fig)
    return [r['run'] for r in select]

def publish(b,rows,phase):
    out=b/'snapshots'/phase
    out.mkdir(parents=True,exist_ok=True)
    save(out/'runtime.json',read(b/'version.json'))
    table=[]
    for r in rows:
        row={k:r[k] for k in ('run','phase','seq','dist','gap','offset','seed','mode','triggered','first','second','aligned2','goal','success','reason','p95','gpu','cpu','rss','seconds','mib','sha','mesh')}
        row.update(arm=r.get('arm'),switch_s=(r.get('switched') or {}).get('sec'),
                   fall_s=(r.get('fall') or {}).get('t'),goal_s=(r.get('goal_state') or {}).get('t'),
                   cmd_history=json.dumps(r['actual']),video=r.get('video'),**r['health'])
        for i in range(2):
            ev=r['events'][i] if i<len(r['events']) else {}
            for k in ['label','aligned','attempt_proxy','contact_samples','alarm','fall','peak_tilt']:
                row[f'o{i+1}_{k}']=ev.get(k)
            for state in ['entry','exit']:
                for k in ['t','speed','z','y','yaw','tilt','vy','vz','foot','depth_mean']:
                    row[f'o{i+1}_{state}_{k}']=(ev.get(state) or {}).get(k)
        for k in ['mean_speed','peak_tilt','support_frac','time_in_gap']:row['gap_'+k]=r['gap_state'].get(k)
        table.append(row)
    with (out/'runs.csv').open('w') as f:
        w=csv.DictWriter(f,table[0],lineterminator='\n');w.writeheader();w.writerows(table)
    charts(out,rows)
    selected=trajectory(out,rows)
    lines=['# PHP 冻结策略实测记录','',f'已完成 {len(rows)} 轮，截至 {phase}。运行版本见 [runtime.json](runtime.json)，逐轮状态见 [runs.csv](runs.csv)。A 为 38 cm，B 为 76 cm。','',
      '分数后方为 95% Wilson 区间（%）。第一、第二列指局部翻越，条件分母只含首障通过的轮次。对准列为其中第二入口对准数。整体完成还要求抵达目标。到达数单列，不要求通过所有障碍。切换数按实际触发计。横向侧过与尝试代理可并存。','',
      '![实测条件](performance.png)','']
    for title,phases,keys in [('单障碍参考',['P1'],'seq dist mode'),('净距与加密',['E1','FINE'],'seq gap mode'),
            ('顺序对照，净距 3 m',['E1','E2'],'seq mode'),('时机筛选',['E4'],'seq gap mode'),
            ('横移对照',['E3','E1'],'offset mode'),('新种子配对确认',['P3'],'seq gap arm mode')]:
        ss=[r for r in rows if r['phase'] in phases and (not ('顺序' in title or '横移' in title) or r['gap']==3)]
        if not ss or not any(r['phase']==phases[0] for r in ss):continue
        lines.extend(['## '+title,'','|'+keys+'|首障|第二给定首障|对准|第二给定首障且对准|整体完成|到达数|切换数|',
                      '|---|---|---|---|---|---|---|---|'])
        for key,g in group(ss,keys):
            lines.append('|'+' '.join(map(str,key))+'|'+'|'.join(stats(g))+'|')
        lines.append('')
    lines+=['## 入口状态与结果','', '以下按首障已经通过的双障碍数据分组。各组混合地形、指令和种子，只用于生成假设。','',
        '|第二入口对准|第二局部结果|轮数|入口速率中位数 m/s|绝对航向角中位数 °|间隙足支撑占比中位数|',
        '|---|---|---:|---:|---:|---:|']
    dd=defaultdict(list)
    for r in rows:
        if len(r['seq'])==2 and r['first'] and r['events'][1]['entry'] and r['gap_state']:
            dd[r['aligned2'],r['events'][1]['label']].append(r)
    for key,g in sorted(dd.items()):
        entry=[r['events'][1]['entry'] for r in g]
        lines.append(f"|{key[0]}|{key[1]}|{len(g)}|{np.median([e['speed'] for e in entry]):.2f}|{np.median([abs(e['yaw']) for e in entry]):.1f}|{np.median([r['gap_state']['support_frac'] for r in g]):.2f}|")
    lines+=['','## 独立配对与解释','']
    test=[r for r in rows if r['phase']=='P3']
    lines+=pairs(test) if test else ['尚未进行独立确认。']
    lines+=['','筛选结果不作为确认集证据。切换未触发仍按原分配计入，异步运行的相同种子不保证完全相同的身体状态。小样本、多重比较及入口对准差异限制解释，不能由条件通过率推断状态变化的因果效应。','',
        '## 轨迹与资源','', '![运动和接触](trajectory.png)','', '图中虚线标出入口时点。轨迹图以 10 Hz 示意，短接触以原始 100 Hz 日志为准。图中记录为 '+ '、'.join(selected)+'。','']
    total=sum(r['seconds'] for r in rows)
    lines+=[f"有效轮次累计 {total/60:.1f} 分钟，折算 {total/3600*1.48:.2f} 元，不含准备、空闲及后处理间隔。每轮中位耗时 {statistics.median(r['seconds'] for r in rows):.1f} s，累计 {sum(r['mib'] for r in rows):.0f} MiB，约 {sum(r['mib'] for r in rows)/total:.2f} MiB/s。采样峰值显存 {max(r['gpu'] for r in rows):.0f} MiB。", '', '数据盘视频目录如下。','']
    lines += ['- '+r['run']+' / '+(r.get('video') or r.get('video_error','')) for r in rows if r.get('video') or r.get('video_error')]
    (out/'report.md').write_text('\n'.join(lines)+'\n')
