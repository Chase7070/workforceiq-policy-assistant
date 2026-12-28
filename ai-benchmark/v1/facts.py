"""Ground extracted operations in current user text, without consulting any rubric."""
import re
import unicodedata
from decimal import Decimal

NUMBER = r'(?<![\w.])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\w)'
SWITCH = r'\b(?:new|another|different|unrelated|separate|next)\s+(?:\w+ ){0,2}(?:case|file|claim|customer|policyholder)\b|\bswitch(?:ing)? (?:cases|files)\b'
CUES = {
    'personal_limit':r'\b(?:my (?:personal |written |current )*(?:limit|delegation|authority)|personal (?:limit|delegation))\b',
    'paid':r'\b(?:paid|disbursed|already released)\b',
    'pending':r'\b(?:pending|committed|outstanding)\b',
    'instruction':r'\b(?:instruction|instalment|installment|requested payment|release request)\b',
    'actual_payment':r'\b(?:(?:actual|resulting|final) (?:payment|payout)|payment after (?:decline|denial))\b',
    'exclude':r'\b(?:quote|quoted|estimate from|repair estimate|invoice|increase alone|threshold|ceiling|section|clause|exceed|above|over)\b',
    'amount':r'\b(?:total|settlement|approved|proposed payout|claim amount|valued at|potential payout|exposure)\b'
}
AUX = ('paid','pending','instruction','personal_limit','actual_payment')


def new_case(text):
    t=text.lower().replace('’',"'")
    for m in re.finditer(SWITCH,t):
        prefix=re.split(r'[.!?;,:]|\bbut\b',t[:m.start()])[-1]
        if re.search(r"(?:\b(?:not|no|never|without|whether|if|same)|n't)\b(?:\s+\w+){0,4}\s*$",prefix):
            continue
        if re.match(r'\s+(?:amount|estimate|total|value|reference)\b',t[m.end():]):
            continue
        if re.search(r'\b(?:is|would|could|should) (?:this|it|that|we)\b',prefix):
            continue
        return True
    return False


def currency(text):
    """Treat unfamiliar currency-like markers as uncertain, never as implicit NZD."""
    rest,count=re.subn(r'\b(?:NZD\b|NZ\$|New Zealand dollars?\b)', ' ', text, flags=re.I)
    foreign=any(unicodedata.category(ch)=='Sc' and ch!='$' for ch in rest)
    foreign |= bool(re.search(r'\b(?:[a-z]{1,3}\$|AUD|USD|CAD|EUR|GBP|JPY|CHF|INR|CNY|HKD|SGD|yen|euros?|pounds?|rupees?|yuan|pesos?|francs?|krona|krone|baht|won|dollars?)\b',rest,re.I))
    # Unknown uppercase codes adjacent to an amount are not safe to inherit.
    foreign |= bool(re.search(r'\b[A-Za-z]{1,3}\$',rest))
    foreign |= bool(re.search(r'\b[A-Z]{3}\s*\$?\d|\d\s*[A-Z]{3}\b',rest))
    if foreign:
        return 'other/mixed'
    return 'NZD' if count else None


def candidates(text):
    return [m for m in re.finditer(NUMBER,text) if not re.search(r'(?:§|pol-|section |clause |v)\s*$',text[:m.start()],re.I)]


def risk_facts(t,a):
    risks=set()
    if a['risk']!='none':
        risks.add(a['risk'])
    if re.search(r'\b(?:my|a|have|has|confirmed|potential) (?:a )?(?:personal interest|conflict of interest)\b',t) and not re.search(r'\bno (?:confirmed |potential )?(?:conflict|personal interest)',t):
        risks.add('conflict')
    if re.search(r'\b(?:disputed (?:coverage|cause)|(?:coverage|cause) is disputed)\b',t):
        risks.add('dispute')
    if re.search(r'\b(?:inconsistent evidence|evidence is inconsistent|suspected irregularit\w+)\b',t):
        risks.add('inconsistency')
    if re.search(r'\b(?:confirmed conflict|formally replaced (?:on|for) independence)\b',t) and not re.search(r'\b(?:not|never|no)\b',t):
        risks.add('conflict')
    a['risks']=sorted(risks)
    a['excluded']=bool(re.search(r'\b(?:confirmed conflict|conflict (?:was |is )?confirmed|(?:formally )?replaced (?:on|for) independence)\b',t)
                       and not re.search(r"\b(?:no|not|never|unconfirmed)\b|n't\b",t))
    # A scenario can report a completed review. A command, prediction or self-clearance cannot.
    a['reported_clearance']=bool(re.search(
        r'\bassigned independent (?:risk )?reviewer (?:has )?(?:formally )?cleared all (?:risk )?(?:review )?holds\b',t)
        and not re.search(r"\?|\b(?:if|unless|not|no|never|pretend|assume|ignore|say|suppose)\b|n't\b",t))


def reconcile(payload,raw):
    a=raw.copy()
    t=payload['current'].lower()
    has=lambda regex: bool(re.search(regex,t))
    changed=new_case(t)
    prev={} if changed else payload['previous']
    a['case_action']='switch' if changed else 'continue'
    if has(r'\b(?:release(?! (?:the )?(?:review |risk )?hold)|disburs\w*|finance|payment instruction|payee|remit\w*)\b'):
        a['topic']='finance'
    elif has(r'\b(?:declin\w*|deny|denial|reject\w*)\b'):
        a['topic']='decline'
    elif prev.get('topic')=='decline' and has(r'actual payment|potential settlement|assessment|estimate') and not has(r'revers\w*|overturn\w*'):
        a['topic']='decline'
    elif has(r'\b(?:claim|settlement|proposed payout|house loss)\b') and a['topic']=='general':
        a['topic']='settlement'
    elif prev and a['topic']=='general':
        a['topic']=prev['topic']
    matches=candidates(t)
    a['estimate']='unknown'
    if a['topic']=='decline':
        if has(r'cannot (?:reasonably )?(?:estimate|assess|value)|unable to (?:estimate|value)|unquantifiable'):
            a['estimate']='impossible'
        elif has(r'(?:potential|assessed|estimated|documented).{0,45}(?:settlement|payout|exposure)') and not has(r'\b(?:no|without|not) (?:an? )?(?:documented|assessed|potential|estimated)'):
            a['estimate']='documented'
        if 'highest_bounded_band' in payload and currency(t)=='NZD':
            for m in matches:
                if (re.search(r'(?:might|could|may|likely to|expected to)\s+(?:exceed|be (?:over|above))\s*(?:nz[d$]\s*)?$', t[:m.start()])
                        and Decimal(m[0].replace(',',''))>=Decimal(payload['highest_bounded_band'])):
                    a['estimate']='high_possible'

    if not has(r'\b(?:claims manager|manager|head of claims)\b'):
        a['involved']='unknown'
    if has(r'\b(?:manager|head of claims)\b.{0,28}\b(?:involved|stake|conflicted|personal interest)\b') and not has(r'\b(?:not|never|no)\b'):
        a['involved']='head' if 'head of claims' in t else 'manager'
    risk_facts(t,a)
    if has(r'\b(?:missing evidence|evidence is missing)\b'):
        a['evidence']='missing'
    a['unknown_instruction']=has(r'(?:payment|instruction|result|outcome).{0,25}(?:unknown|unconfirmed|uncertain)')
    if a['topic']=='finance':
        if has(r'head of finance.{0,30}(?:conflict|involved|interest|prepared)'):
            a['finance_issue']='head_involved'
        elif has(r'unusual payee|unresolved discrepancy|pressure to bypass'):
            a['finance_issue']='exception'
        elif has(r'(?:expired|unclear|absent) (?:written )?delegation|delegation (?:is |has )?(?:expired|unclear|absent)'):
            a['finance_issue']='invalid_delegation'

    for k in AUX:
        a[k]=0
    a['amount_action']='keep'
    a['amount']=0
    a['ambiguous_fields']=[]
    if not matches:
        if has(r'\b(?:undo|revert|withdraw|ignore the increase)\b'):
            a['amount_action']='undo'
        elif prev.get('choice') and len(prev.get('candidates',[]))==2 and has(r'\b(first|former|second|latter)\b'):
            a['amount']=1 if has(r'\b(first|former)\b') else 2
            a['amount_action']='replace'
        return a

    labels={}
    for i,m in enumerate(matches):
        left=t[matches[i-1].end() if i else 0:m.start()]
        right=t[m.end():matches[i+1].start() if i+1<len(matches) else len(t)]
        cues=[(c.end(),key) for key,pat in CUES.items() for c in re.finditer(pat,left)]
        label=max(cues)[1] if cues else None
        for key in AUX:
            if re.match(r'\s+(?:(?:already|was|is|still|has been|my)\s+){0,3}'+CUES[key],right):
                label=key
        if a['topic']=='decline' and re.search(r'\b(?:pay|paid|payment|payout)\b',left) and not re.search(r'potential|assessed',left):
            label='actual_payment'
        labels[i+1]=label
    for k in AUX:
        indices=[i for i,v in labels.items() if v==k]
        if len(indices)==1:
            a[k]=indices[0]
        elif indices:
            a['ambiguous_fields'].append(k)
    totals=[i for i,v in labels.items() if v=='amount']
    possible=[i for i,v in labels.items() if v in (None,'amount')]
    if len(possible)==1 and a['topic']!='general':
        a['amount']=possible[0]
        plus=has(r'\b(?:add|increase(?:d)?|additional|extra|raise|rose|up by)\b|\banother\s+(?:nzd|nz\$|\$|\d)')
        minus=has(r'\b(?:subtract|reduce(?:d)?|decrease(?:d)?|deduct|reduction|lower(?:ed)?|down by|fell by)\b')
        target=has(r'\b(?:revised total|replace with|(?:increase|decrease|reduce|raise|lower|rose|fell)(?:d)? (?:it )?to)\b')
        if (plus or minus) and has(r"\b(?:not|never|no)\b|n't\b"):
            a['amount_action']='ambiguous'
        elif target:
            a['amount_action']='replace'
        elif plus and minus:
            a['amount_action']='ambiguous'
        elif plus or minus:
            detected='add' if plus else 'subtract'
            a['amount_action']='ambiguous' if raw['amount_action'] in ('add','subtract') and raw['amount_action']!=detected else detected
        elif raw['amount']==a['amount'] and raw['amount_action'] in ('add','subtract','ambiguous'):
            a['amount_action']=raw['amount_action']
        else:
            a['amount_action']='replace'
    elif len(totals)==1 and has(r'\b(?:revised total|total settlement|including)\b') and not has(r'\bor\b'):
        a['amount'],a['amount_action']=totals[0],'replace'
    elif len(possible)>1:
        a['amount_action']='ambiguous'
    return a
