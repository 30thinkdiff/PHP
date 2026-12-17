"""Generate the evidence tables and figures from audit_episodes.py and extract_frames.py."""
from pathlib import Path
import sys, json, csv, math, statistics, collections
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import PercentFormatter

import itertools

out=Path(sys.argv[1])
out.mkdir(exist_ok=True,parents=True)
rows=[json.loads(x) for j in ['01','02'] for x in open(j+'.jsonl')]
assert [r['index'] for r in rows]==list(range(1,149))
assert len(set(r['run'] for r in rows))==148
assert all(e['support'] and e['contact_samples']>0 for r in rows for e in r['events'] if e['label']=='pass')
hold=rows[100:124]
extra=rows[124:]
assert len(set(r['mesh'] for r in rows[112:]))==1
modes=('L','LHP','LHD')
labels=['全程低速','首障前加速','首障后加速']
palette=['#345581','#00826C','#C15B24']
ink='#152F48'
def group(rr,**kw):
    return [r for r in rr if all(r[k]==v for k,v in kw.items())]

def write(name,items):
    with (out/(name+'.csv')).open('w') as f:
        w=csv.DictWriter(f,items[0].keys(),lineterminator='\n')
        w.writeheader()
        for item in items:
            w.writerow({k:round(v,6) if isinstance(v,float) else v for k,v in item.items()})

def interval(s,n):
    if not n:return None,None
    z=1.959963984540054
    p=s/n
    u=(p+z*z/(2*n))/(1+z*z/n)
    h=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return max(0,u-h),min(1,u+h)

def contrast(a,b,caption):
    u={r['seed']:r for r in a}
    v={r['seed']:r for r in b}
    assert set(u)==set(v) and len(u)==len(a)==len(b) and all(u[k]['mesh']==v[k]['mesh'] for k in u)
    c=collections.Counter((u[k]['success'],v[k]['success']) for k in u)
    win,loss=c[False,True],c[True,False]
    return dict(contrast=caption,n=len(u),control=a[0]['mode'],intervention=b[0]['mode'],
         gain=win,loss=loss,both_pass=c[True,True],both_not_done=c[False,False],
         difference=(win-loss)/len(u),p_exact=min(1.,2*sum(math.comb(win+loss,i) for i in range(min(win,loss)+1))/2**(win+loss)))

write('contrasts',[contrast(group(hold,seq=s,arm='constant'),group(hold,seq=s,arm='alternative'),'P3_'+s) for s in ('AA','BB')]+
      [contrast(group(extra,mode=m),group(extra,mode='LHP'),'timing_'+m) for m in ['LHD','L']])

summary=[]
for key,items in itertools.groupby(sorted(rows,key=lambda r:tuple(r[k] for k in ('phase','seq','dist','gap','offset','mode'))),
      key=lambda r:tuple(r[k] for k in ('phase','seq','dist','gap','offset','mode'))):
    a=list(items); n=len(a)
    cond=[r for r in a if r['first'] and len(r['seq'])==2]
    aligned=[r for r in cond if r['aligned2']]
    summary.append(dict(zip(['phase','seq','dist','gap','offset','mode'],key)))
    for k,l,fn in [('first',a,'first'),('second_given_first',cond,'second'),('second_when_aligned',aligned,'second'),
                   ('goal',a,'goal'),('success',a,'success')]:
        s=sum(r[fn] for r in l)
        lo,hi=interval(s,len(l))
        summary[-1].update({k+'_n':len(l),k+'_pass':s,k+'_lo':lo,k+'_hi':hi})
write('conditions',summary)
detail=[]
for r in rows:
    rec={k:r[k] for k in ('index','run','phase','seq','dist','gap','offset','mode','seed','first','second','aligned2','goal','success','reason','sha','mesh','seconds','mib','gpu','cpu','rss','p95','triggered')}
    sw=r['switched'] or {}
    rec.update(switch_s=sw.get('sec'),switch_x=(sw.get('trigger') or [None,None])[1],delay_s=sw.get('latency'),
        commands=json.dumps(r['actual']),goal_s=(r['goal_state'] or {}).get('t'),fall_s=(r['fall'] or {}).get('t'),
        arm=r.get('arm'),frames=r.get('frames'),video=r.get('video'),replay_max=max(r['replay']),**r['health'])
    for k in ['t','speed','height','y','yaw','depth_mean','lr','next_lr','next_mean','cmd']:
        rec['pre_'+k]=r['pre'].get(k)
    for k in ['time_in_gap','support_frac','peak_tilt','mean_speed']:rec['gap_'+k]=r['gap_state'].get(k)
    for i in range(2):
        e=r['events'][i] if i<len(r['events']) else {}
        tag='o'+str(i+1)+'_'
        for k in ['label','attempt_proxy','alarm','fall','contact_samples','inside','aligned','peak_tilt']:
            rec[tag+k]=e.get(k)
        rec[tag+'contact_intervals']=json.dumps(e.get('contact',{}),separators=(',',':'))
        for mark in ('entry','center','exit','support'):
            for k in ('t','x','y','z','speed','vx','vy','vz','yaw','tilt','foot','cmd','depth_mean'):
                rec[tag+mark+'_'+k]=(e.get(mark) or {}).get(k)
    detail.append(rec)
write('all148',detail)
write('timing24',detail[-24:])
print('Totals',collections.Counter(r['reason'] for r in rows))
families={x.name for x in font_manager.fontManager.ttflist}
plt.rcParams.update({'font.family':next(x for x in ['Noto Sans CJK SC','Noto Sans CJK JP','WenQuanYi Zen Hei','SimHei'] if x in families),
 'font.size':10,'axes.unicode_minus':False,'axes.labelcolor':ink,'text.color':ink,'xtick.color':ink,'ytick.color':ink,
 'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False})
def axis(a,title=''):
    a.grid(axis='y',alpha=.23);a.set_axisbelow(True)
    a.tick_params(length=0)
    if title:a.set_title(title,loc='left',weight='bold',fontsize=12,pad=10,color=ink)
def save(f,name):
    f.savefig(out/(name+'.png'),dpi=138,bbox_inches='tight',pad_inches=.22,facecolor='white')
    plt.close(f)

fig,axs=plt.subplots(2,2,figsize=(12.5,7.3))
fig.subplots_adjust(hspace=.52,wspace=.25,top=.85,bottom=.12)
fig.text(.10,.949,'固定档位下的双台表现',fontsize=18,weight='bold')
gaps=[1.5,2,3,3.5,4]
a=[r for r in rows if r['phase'] in ('E1','FINE')]
for i,(mode,col) in enumerate(zip(('L','H'),palette[0::2])):
    gg=[group(a,mode=mode,gap=g) for g in gaps]
    vals=[np.mean([r['success'] for r in g]) for g in gg]
    cis=[interval(sum(r['success'] for r in g),len(g)) for g in gg]
    axs[0,0].errorbar(np.array(gaps)+(-.032 if i==0 else .032),vals,
      yerr=[np.maximum(0,np.array(vals)-[e[0] for e in cis]),np.maximum(0,[e[1] for e in cis]-np.array(vals))],
      marker='o' if i==0 else 's',color=col,ls='-',capsize=3,label=mode)
    for j,k in enumerate(['mean_speed','support_frac']):
        a0=axs[j,1]
        a0.plot(gaps,[np.mean([r['gap_state'][k] for r in g]) for g in gg],'o-',color=col,label=mode)
    s=[r for r in rows if r['phase'] in ('E2','E1') and r['gap']==3 and r['mode']==mode]
    seqs=['AA','AB','BA','BB']
    for j,seq in enumerate(seqs):
        g=group(s,seq=seq)
        x=j+(-.18 if i==0 else .18)
        top=sum(r['second'] for r in g)
        n=sum(r['success'] for r in g)
        axs[1,0].bar(x,top,width=.31,facecolor=col,alpha=.22)
        axs[1,0].bar(x,n,width=.31,facecolor=col)
        axs[1,0].text(x,top+.06,f'{top} → {n}',ha='center',fontsize=9,color=col)
for ax,title in zip(axs.flat,['双低台整体完成率与 95% Wilson 区间','台间平均水平速率（m/s）','3 m 净距下的第二台通过数 → 整体完成数','台间有足部支撑的时间比例']):
    axis(ax,title)
    if ax!=axs[1,0]: ax.set_xticks(gaps);ax.set_xlabel('净间距（m）')
axs[1,0].set_xticks(range(4),seqs)
axs[1,0].set_ylim(0,2.48);axs[1,0].set_yticks([0,1,2])
axs[0,0].set_ylim(0,1.1);axs[0,0].yaxis.set_major_formatter(PercentFormatter(1))
axs[1,1].yaxis.set_major_formatter(PercentFormatter(1))
fig.legend(*axs[0,1].get_legend_handles_labels(),loc='upper right',bbox_to_anchor=(.90,1.00),ncol=2,frameon=False)
fig.text(.10,.018,'A 为 38 cm，B 为 76 cm。每档每种净距 2 轮，3.5 m 为 4 轮。顺序对照每档 2 轮，浅色为通过第二台但未完成目标的轮次。',fontsize=10)
save(fig,'spacing')

fig,axs=plt.subplots(1,3,figsize=(13,4.5))
fig.subplots_adjust(left=.09,right=.98,top=.77,bottom=.24,wspace=.35)
fig.text(.055,.928,'双高台   /   从相同低速档起步，什么时候加速？',fontsize=17,weight='bold')
fig.text(.055,.866,'8 个新种子，每个种子执行 3 种指令。每条细线连接同一随机种子的独立运行。',fontsize=10)
for i,(m,color) in enumerate(zip(modes,palette)):
    g=group(extra,mode=m)
    n=sum(r['success'] for r in g)
    lo,hi=interval(n,8)
    axs[0].errorbar(i,n/8,yerr=[[n/8-lo],[hi-n/8]],fmt='o',ms=9,color=color,capsize=5)
    axs[0].text(i,n/8+.065,f'{n}/8',color=color,ha='center',weight='bold')
for j,(key,state,title) in enumerate([('yaw','support','首障后支撑时的骨盆偏航（°）'),('y','entry','第二台入口横向位置（m）')],1):
    ax=axs[j]
    if key=='y':ax.axhspan(-.75,.75,color='#ccece5',alpha=.55)
    for seed in range(201,209):
        vals=[group(extra,seed=seed,mode=m)[0]['events'][j-1][state][key] for m in modes]
        ax.plot(range(3),vals,lw=.85,color='#8d9ca7',alpha=.65)
        ax.scatter(range(3),vals,c=palette,s=26,zorder=3)
    axis(ax,title)
axis(axs[0],'任务完成率与 95% Wilson 区间')
axs[0].set_ylim(-.06,1.2);axs[0].set_yticks([0,.25,.50,.75,1]);axs[0].yaxis.set_major_formatter(PercentFormatter(1))
for ax in axs:
    ax.set_xlim(-.34,2.34);ax.set_xticks(range(3),labels);ax.tick_params(axis='x',labelsize=9)
fig.text(.055,.065,'浅绿色为第二台横向范围。入口在近端前 0.65 m。正值向左，负值向右。对准仅按横向位置判定。')
save(fig,'timing')
signals=np.load('signals.npz')
fig=plt.figure(figsize=(12.8,10.6))
gs=fig.add_gridspec(5,3,height_ratios=[1.65,1,1,1,.9],top=.91,bottom=.09,wspace=.18,hspace=.57)
fig.text(.097,.96,'种子 201   /   同一双高台场景下的三个真实闭环结果',fontsize=17,weight='bold')
ax=fig.add_subplot(gs[0,:])
for xpos in (3,7):
    ax.add_patch(Rectangle((xpos,-.75),1,1.5,color='#c9d3dc'))
    ax.text(xpos+.5,.84,'76 cm',ha='center',weight='bold')
ax.add_patch(Rectangle((9.5,-1.5),1,3,color='#cfefdb'))
ax.text(10,1.58,'目标区',ha='center')
ax.set(xlim=(0,10.8),ylim=(-3.6,2.0),xlabel='',ylabel='横向 Y（m）')
axis(ax)
for j,(m,label,color) in enumerate(zip(modes,labels,palette)):
    r=group(extra,mode=m,seed=201)[0]
    t,x,y,z,yaw,tilt,v,foot,touch=np.array(r['trace']).T
    ax.plot(x,y,color=color,label=label,lw=2.4)
    if r['switched']:
        tt=r['switched']['sec']
        ax.scatter(np.interp(tt,t,x),np.interp(tt,t,y),s=65,color=color,edgecolor='white',marker='D',zorder=5)
    first=fig.add_subplot(gs[1,j]);axis(first,label+'   ·   '+('完成' if r['success'] else '侧方经过'))
    first.plot(t,v,color=color);first.set_ylim(0,3.6)
    second=fig.add_subplot(gs[2,j]);axis(second)
    second.plot(t,yaw,color=color,lw=1.5);second.plot(t,tilt,color='#757e88',ls='--',lw=1.2)
    second.set_ylim(-180,180);second.set_yticks([-180,-90,0,90,180])
    third=fig.add_subplot(gs[3,j]);axis(third)
    c=signals[m+'_contact']
    for k in (0,1,2):
        third.fill_between(c[:,0],k-.28,k+.28,where=c[:,k+1]>0,color=color,step='post')
    third.set(yticks=[0,1,2],ylim=(-.5,2.5),xlabel='时间（s）')
    third.set_yticklabels(['脚踝','膝','手'] if j==0 else ['','',''])
    for a0 in [first,second,third]:
        if r['switched']:a0.axvline(r['switched']['sec'],color=color,ls=':',alpha=.9)
        a0.axvline(r['events'][1]['entry']['t'],color='#465d72',ls='-.',lw=1)
        a0.set(xlim=(0,21),xticks=[0,5,10,15,20])
        if j and a0!=third:a0.tick_params(labelleft=False)
    if j==0:
        first.set_ylabel('水平速率（m/s）');second.set_ylabel('偏航与倾角（°）');third.set_ylabel('实体接触')
    img=fig.add_subplot(gs[4,j])
    img.imshow(signals[m][3],vmin=-.5,vmax=.5,cmap='gray',interpolation='nearest')
    img.set_title('第二台入口   %.2f s'%signals[m+'_sec'][3],fontsize=10)
    img.axis('off')
ax.legend(loc='lower left',ncol=3,frameon=False)
fig.text(.10,.028,'俯视图横轴为 X（m）。菱形与竖点线为切档，竖点划线为第二台入口。实线为偏航角，灰虚线为倾角。接触含地面与台面。底行为实际策略深度帧，深色较近。',fontsize=9.8)
save(fig,'triad')

fig,axs=plt.subplots(1,2,figsize=(12.8,4.7))
fig.subplots_adjust(top=.74,wspace=.20,bottom=.22)
fig.text(.1,.92,'切档筛选与独立确认',fontsize=17,weight='bold')
fig.text(.1,.845,'每格为完成数 / 总数。筛选组与确认组使用不同的种子。',fontsize=10)
ax=axs[0]
ms=['L','H','LHP','LHN','LHD','HLP','HLN','HLD']
data=np.array([[sum(r['success'] for r in group(rows,phase='E4',seq=s,mode=m)) for m in ms] for s in ('AA','BB')])
ax.imshow(data,aspect='auto',cmap=matplotlib.colors.ListedColormap(['#edc7ac','#edf2f5','#a8dfd6']),vmin=0,vmax=2)
for i,j in itertools.product(range(2),range(8)):ax.text(j,i,'%d/2'%data[i,j],ha='center',va='center',weight='bold')
ax.set_xticks(range(8),ms);ax.set_yticks(range(2),['AA','BB'])
ax.set_title('E4   /   8 种指令、两种组合',loc='left',pad=12,weight='bold')
ax=axs[1]
axis(ax,'P3   /   新种子下固定档与选定切换档')
for i,(seq,m) in enumerate([('AA','L'),('AA','HLP'),('BB','H'),('BB','LHP')]):
    g=group(hold,seq=seq,mode=m)
    n=sum(r['success'] for r in g)
    lo,hi=interval(n,len(g));v=n/len(g)
    ax.errorbar(i,v,yerr=[[v-lo],[max(0,hi-v)]],color=palette[i%2],fmt='o',capsize=6,ms=9)
    ax.text(i,v+.06,f'{n}/6',ha='center',weight='bold')
ax.set_xticks(range(4),['AA · L','AA · HLP','BB · H','BB · LHP'])
ax.set_yticks([0,.25,.50,.75,1]);ax.set_ylim(0,1.18);ax.set_xlim(-.5,3.5);ax.yaxis.set_major_formatter(PercentFormatter(1))
fig.text(.1,.07,'L 低速，H 高速。P 在首障前 1.6 m 切换，N 为 0.8 m，D 为越过首障远端后首次脚部接地。误差线为 95% Wilson 区间。')
save(fig,'commands')
