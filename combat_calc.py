#!/usr/bin/env python3
"""Melvor Idle 2 战斗评估器（用导出的存档 + MelvorBase.json）"""
import json, math, struct, re, os

HERE=os.path.dirname(os.path.abspath(__file__))
D=json.load(open(os.path.join(HERE,'MelvorBase.json'), encoding='utf-8')); O=D['Objects']
ITEMS={i['Id']:i for i in O['Item']}
ENEMIES={e['Id']:e for e in O['Enemy']}
ATKS={a['Id']:a for a in O['Attack']}
def burst_pct(aid):
    a=ATKS.get(aid)
    if not a: return 1.0
    tot=0
    for h in a.get('Hits',[]):
        pct=0
        for dm in h.get('Damage',[]):
            f=dm.get('Formula',{})
            pct+=f.get('Data',{}).get('Percent',1) if f.get('Type','').endswith('NormalDamage') else 1
        tot+=h.get('Count',1)*pct
    return tot or 1.0

# ---- 当前状态（从存档解出） ----
LV={'Attack':58,'Strength':62,'Defence':56,'Hitpoints':62,'Ranged':59,'Magic':46}
MAX_HP=LV['Hitpoints']*10
AUTO_EAT_THRESHOLD=0.30   # 基础25% + Auto Eat 2
THRESHOLD_HP=round(MAX_HP*AUTO_EAT_THRESHOLD)

LOADOUTS={
 'melee':['AdamantHelmetU','HobgolbinChiefCape','AmuletOfMelee','ToxicRazorsScimitar','AdamantPlatebodyU','MantisDefender','AdamantPlatelegsU','SilverTopazRing','BasicSlayerGauntlet','AdamantBootsU'],
 'magic':['AirWizardHatU','HobgolbinChiefCape','AmuletOfMagic','ToxicPowderWand','AirWizardRobesU','MantisDefender','AirWizardBottomsU','NecromancerAcolyteRing','BasicWizardMitts','EnsnaringBoots'],
 'ranged':['SiltspinnerCoif','HobgolbinChiefCape','EliteAmuletOfRanged','AdamantArrows','ToxicStrikesBow','VenomQueenBody','ChainmailChapsU','PestilenceRing','ChainmailVambraces','HarpyBoots'],
}
def loadout_stats(ids):
    st={}; prot=0; power=0
    seen=set()
    for n in ids:
        if n in seen: continue
        seen.add(n)
        it=ITEMS.get(n)
        if not it: continue
        eq=(it.get('Capabilities',{}) or {}).get('MelvorBase:Equipment',{})
        for x in (eq.get('Stats',{}) or {}).get('Stats',[]):
            k=x['Stat'].split(':')[-1]; st[k]=st.get(k,0)+x['Value']
        for pr in (eq.get('Stats',{}) or {}).get('ProtectionRatings',[]):
            if pr['DamageType'].endswith('Normal'): prot+=pr['Value']
        for pw in (eq.get('Stats',{}) or {}).get('PowerRatings',[]):
            if pw['DamageType'].endswith('Normal'): power+=pw['Value']
    return st,prot,power

STYLES={
 'melee':dict(style='Melee',stance='Slash',lvl='Strength',atk_stat='SlashAttackBonus',def_stat='SlashDefenceBonus',xp={'Attack':0.12,'Strength':0.28}),
 'ranged':dict(style='Ranged',stance='Accurate',lvl='Ranged',atk_stat='AccurateAttackBonus',def_stat='AccurateDefenceBonus',xp={'Ranged':0.4}),
 'magic':dict(style='Magic',stance='Offensive',lvl='Magic',atk_stat='OffensiveAttackBonus',def_stat='OffensiveDefenceBonus',xp={'Magic':0.4}),
}
ADV={'Melee':'Ranged','Ranged':'Magic','Magic':'Melee'}  # A beats B

def enemy_lv(e,k):
    for x in e['Levels']:
        if x['Key'].split(':')[-1]==k: return x['Value']
    return 1
def enemy_stat(e,k):
    for x in e['Stats']['Stats']:
        if x['Stat'].split(':')[-1]==k: return x['Value']
    return 0
def enemy_ratings(e):
    pw=0; pr=0
    for x in (e['Stats'].get('PowerRatings') or []):
        if x['DamageType'].endswith('Normal'): pw=x['Value']
    for x in (e['Stats'].get('ProtectionRatings') or []):
        if x['DamageType'].endswith('Normal'): pr=x['Value']
    return pw,pr
def stance_style(e,sid):
    if sid in ('Stab','Slash','Crush','Block'): return 'Melee'
    if sid in ('Accurate','Powerful','LongRange'): return 'Ranged'
    return 'Magic'

def enemy_max_hit(e,style):
    if style=='Melee':
        L=enemy_lv(e,'Strength'); return math.floor(22+L+(L+17)*enemy_stat(e,'MeleeStrengthBonus')/64)
    if style=='Ranged':
        L=enemy_lv(e,'Ranged'); return math.floor(22+L+(L+17)*enemy_stat(e,'RangedStrengthBonus')/64)
    sm=enemy_stat(e,'SpellMaxHit'); db=enemy_stat(e,'MagicDamageBonus'); L=enemy_lv(e,'Magic')
    return math.floor(sm*(1+db)*(1+(L+1)/200))

def resistance(attacker_power,defender_prot,triangle=0.0):
    if attacker_power+defender_prot==0: r=0.0
    else: r=defender_prot/(attacker_power+defender_prot)
    r=min(0.7,max(0.0,r))
    r=r*(1+triangle)
    return min(1.0,max(0.0,r))

def hit_chance(A,E):
    if A<=0 or E<=0: return 0.0
    r=A/(2*E) if A<E else 1-E/(2*A)
    return min(1.0,max(0.0,r))

def player_profiles():
    out={}
    for key,ids in LOADOUTS.items():
        st,prot,power=loadout_stats(ids)
        # 当前 Astrology 活跃节点加成
        if key=='melee':
            st['SlashAttackBonus']=st.get('SlashAttackBonus',0)+12
            st['MeleeStrengthBonus']=st.get('MeleeStrengthBonus',0)+6
        elif key=='ranged':
            st['AccurateAttackBonus']=st.get('AccurateAttackBonus',0)+15
        elif key=='magic':
            st['OffensiveAttackBonus']=st.get('OffensiveAttackBonus',0)+10
        s=STYLES[key]
        L=LV[s['lvl']]
        if key=='melee':
            mh=math.floor(22+LV['Strength']+(LV['Strength']+17)*st.get('MeleeStrengthBonus',0)/64)
            atk_lv=LV['Attack']
        elif key=='ranged':
            mh=math.floor(22+LV['Ranged']+(LV['Ranged']+17)*st.get('RangedStrengthBonus',0)/64)
            atk_lv=LV['Ranged']
        else:
            sm=75; db=st.get('MagicDamageBonus',0)
            mh=math.floor(sm*(1+db)*(1+(LV['Magic']+1)/200))
            atk_lv=LV['Magic']
        acc=math.floor((atk_lv+9)*(st.get(s['atk_stat'],0)+64))
        eva_def=math.floor((LV['Defence']+9)*(st.get(s['def_stat'],0)+64))
        interval=st.get('AttackInterval',2600)/1000
        out[key]=dict(key=key,style=s['style'],stance=s['stance'],mh=mh,acc=acc,
                      evasion_def=eva_def,prot=prot,power=power,interval=interval,
                      xp=s['xp'],stats=st)
    return out

PROFILES=player_profiles()

def enemy_profile(e, player_key):
    p=PROFILES[player_key]
    # enemy offense: worst stance
    max_hit=0; e_acc=0; e_interval=3000; e_style=None
    for ws in (e.get('Stances') or []):
        sid=ws['Stance'].split(':')[-1]; es=stance_style(e,sid)
        mh=enemy_max_hit(e,es)
        # attack bonus for that stance
        ab=enemy_stat(e,sid+'AttackBonus')
        if es=='Magic': ab=enemy_stat(e,'OffensiveAttackBonus'); alv=LV['Magic'] if False else enemy_lv(e,'Magic')
        else: alv=enemy_lv(e,'Attack') if es=='Melee' else enemy_lv(e,'Ranged')
        acc=math.floor((alv+9)*(ab+64))
        if mh>max_hit or (mh==max_hit and acc>e_acc):
            max_hit=mh; e_acc=acc; e_style=es
    # enemy evasion vs player stance
    ev=math.floor((enemy_lv(e,'Defence')+9)*(enemy_stat(e,p['stance']+'DefenceBonus')+64))
    # triangles
    p_adv = ADV.get(p['style'])==(e_style or 'Melee')
    e_adv = ADV.get(e_style or 'Melee')==p['style']
    # player dmg triangle
    p_mh=max_hit*0 + p['mh']*(1.1 if p_adv else 0.9 if e_adv else 1.0)
    epw,epr=enemy_ratings(e)
    en_res=resistance(p['power'],epr,0.15 if p_adv else -0.15 if e_adv else 0.0)
    # enemy dmg triangle
    e_mh=max_hit*(1.1 if e_adv else 0.9 if p_adv else 1.0)
    p_res=resistance(epw,p['prot'],0.15 if p_adv else -0.15 if e_adv else 0.0)
    # hit chances
    phc=hit_chance(p['acc'],ev)
    ehc=hit_chance(e_acc,p['evasion_def']) if e_acc else 0.0
    # dps
    dmg_per_hit=p_mh/2*(1-en_res)
    dps=phc*dmg_per_hit/p['interval']
    e_dmg=e_mh*(1-p_res)
    edps=ehc*(e_mh/2*(1-p_res))/(e_interval/1000)
    burst=1.0
    for a in (e.get('Attacks') or []):
        burst=max(burst,burst_pct(a.get('Attack','').split(':')[-1]))
    e_dmg_burst=e_mh*burst*(1-p_res)
    return dict(mh=max_hit,e_style=e_style,e_acc=e_acc,e_mh=e_mh,p_res=p_res,e_dmg=e_dmg_burst,burst=burst,
                phc=phc,dps=dps,edps=edps,epw=epw,epr=epr,en_res=en_res,ev=ev)

if __name__=='__main__':
    print(f"MaxHP={MAX_HP} autoEat={AUTO_EAT_THRESHOLD:.0%} -> threshold {THRESHOLD_HP} HP")
    for k,p in PROFILES.items():
        print(f"{k:7} stance={p['stance']:10} maxHit={p['mh']:>4} acc={p['acc']:>6} prot={p['prot']:>4} power={p['power']:>5} interval={p['interval']}s")
    print()
    # rank enemies per style
    # 固定区域映射：排除任务区域/任务步骤区域，以及没有固定 CombatArea 的副本 boss
    # （任务结束后这些区域/怪物无法再选择，不能作为常驻刷点）
    area_of={}
    for a in O['CombatArea']:
        cat=a.get('Category','')
        reqs=a.get('UnlockRequirements') or []
        is_quest = cat == 'MelvorBase:Quests' or any(
            str(r.get('Type','')).endswith('QuestStepActive') for r in reqs)
        if is_quest:
            continue
        for eid in a.get('Enemies',[]):
            area_of[eid.split(':')[-1]]=a.get('DisplayName',a['Id'])
    allowed=set(area_of)
    print(f"（已过滤任务区域/非固定区域怪：{len(ENEMIES)-len(allowed)} 只，只保留固定 CombatArea）")
    for key in ['melee','ranged','magic']:
        rows=[]
        for eid,e in ENEMIES.items():
            if eid not in allowed: continue
            if not e.get('Stances'): continue
            pr=enemy_profile(e,key)
            hp=enemy_lv(e,'Hitpoints')
            avg_dmg=max(0.5, pr['mh']/2*(1-pr['en_res']))
            hits=math.ceil(hp/avg_dmg) if hp>0 else 1
            kill_time=hits*PROFILES[key]['interval']/max(pr['phc'],0.05)
            xp_kill=hp*(sum(PROFILES[key]['xp'].values())+0.133)
            xp_rate=xp_kill/kill_time*3600
            safe=pr['e_dmg']<THRESHOLD_HP*0.85
            rows.append((safe,xp_rate,pr,pr['e_mh'],eid,e))
        rows.sort(key=lambda x:-x[1])
        print(f"=== {key} top safe ===")
        n=0
        for safe,xp_rate,pr,emh,eid,e in rows:
            if not safe: continue
            n+=1
            if n>12: break
            hp=enemy_lv(e,'Hitpoints')
            print(f"  {e.get('DisplayName',eid):26} HP{hp:<5} 敌maxHit{pr['e_mh']:<4}(爆发受{pr['e_dmg']:.0f} x{pr['burst']:.1f}) 我命中{pr['phc']:.0%} DPS{pr['dps']:.1f} XP/h{xp_rate:.0f}  {area_of.get(eid,'')}")
