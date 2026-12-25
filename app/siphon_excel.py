"""只读Excel流水，统一秒级时间；按跨文件多重集去重，保留同秒重复交易。"""
from collections import Counter,defaultdict
from datetime import datetime,date,timedelta
from decimal import Decimal,InvalidOperation
from io import BytesIO
import hashlib,json,zipfile


def read_excel(data,name):
    if len(data)>15*1024*1024:raise ValueError('单个文件不能超过15MB。')
    sheets={}
    if data.startswith(b'PK'):
        import openpyxl
        with zipfile.ZipFile(BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist())>120*1024*1024:raise ValueError('Excel展开过大，未读取。')
        b=openpyxl.load_workbook(BytesIO(data),read_only=True,data_only=False)
        try:
            for s in b:
                if s.max_row>50001 or s.max_column>100:raise ValueError('工作表超过50000行或100列。')
                sheets[s.title]=[list(r) for r in s.values]
        finally:b.close()
    elif data.startswith(bytes.fromhex('d0cf11e0')):
        import xlrd
        b=xlrd.open_workbook(file_contents=data)
        try:
            for s in b.sheets():
                if s.nrows>50001 or s.ncols>100:raise ValueError('工作表超过50000行或100列。')
                rows=[]
                for i in range(s.nrows):
                    rows.append([xlrd.xldate_as_datetime(c.value,b.datemode) if c.ctype==xlrd.XL_CELL_DATE else c.value for c in s.row(i)])
                sheets[s.name]=rows
        finally:b.release_resources()
    else:raise ValueError('请上传真正的.xls或.xlsx文件，不能只修改扩展名。')
    return sheets


def parse_rows(sheets,filename):
    result=[];errors=[]
    for sheet,rows in sheets.items():
        if not any(any(v not in (None,'') for v in row) for row in rows):continue
        header=None
        for index,row in enumerate(rows[:20]):
            columns={str(v).strip():i for i,v in enumerate(row) if v is not None}
            if all(k in columns for k in ('日期','玩家','原因','数量')):header=(index,columns);break
        if header is None:errors.append(dict(file=filename,sheet=sheet,row=1,error='未找到日期、玩家、原因、数量四列表头'));continue
        offset,columns=header
        for line,row in enumerate(rows[offset+1:],offset+2):
            if all(v in (None,'') for v in row):continue
            try:
                values=[row[columns[k]] if columns[k]<len(row) else None for k in ('日期','玩家','原因','数量')]
                moment,player,reason,amount=values
                if any(isinstance(v,str) and v.startswith('=') for v in values):raise ValueError('关键字段含公式，请粘贴为值后重试')
                player=str(player or '').strip();reason=str(reason or '').strip()
                if not player or len(player)>100:raise ValueError('玩家名为空或过长')
                if reason not in ('存入','取出'):raise ValueError('原因必须为存入或取出')
                amount=Decimal(str(amount))
                if not amount.is_finite() or amount!=amount.to_integral_value() or not 0<abs(amount)<=10**9:raise ValueError('数量必须是非零整数')
                amount=int(amount)
                if (reason=='存入' and amount<0) or (reason=='取出' and amount>0):raise ValueError('数量正负与存入/取出不一致，未自动改符号')
                if isinstance(moment,(float,int)):
                    moment=datetime(1899,12,30)+timedelta(days=moment)
                elif isinstance(moment,date) and not isinstance(moment,datetime):moment=datetime.combine(moment,datetime.min.time())
                elif isinstance(moment,str):moment=datetime.fromisoformat(moment.strip().replace('/','-').replace('Z','+00:00'))
                if not isinstance(moment,datetime):raise ValueError('日期无效')
                if moment.tzinfo:
                    from datetime import timezone
                    moment=moment.astimezone(timezone(timedelta(hours=8))).replace(tzinfo=None)
                moment=(moment+timedelta(microseconds=500000)).replace(microsecond=0)
                stamp=moment.isoformat(sep=' ')
                identity=json.dumps([stamp,player.casefold(),reason,amount],ensure_ascii=False,separators=(',',':'))
                result.append(dict(at=stamp,name=player,key=player.casefold(),reason=reason,amount=amount,base=hashlib.sha256(identity.encode()).hexdigest(),file=filename,sheet=sheet,row=line))
            except (ValueError,TypeError,InvalidOperation,OverflowError) as error:errors.append(dict(file=filename,sheet=sheet,row=line,error=str(error)))
    return result,errors


def combine(files,resolutions=None):
    resolutions=resolutions or {}
    unique={};counts=[];errors=[];groups=defaultdict(list)
    for filename,data in files:
        rows,invalid=parse_rows(read_excel(data,filename),filename);errors.extend(invalid)
        occurrences=Counter()
        for row in rows:
            occurrences[row['base']]+=1
            row['ordinal']=occurrences[row['base']]
            row['identity']=row['base']+':'+str(row['ordinal'])
            if row['base'] in resolutions and row['ordinal']>resolutions[row['base']]:continue
            groups[row['base']].append(row)
            if row['identity'] not in unique:unique[row['identity']]={**row,'sources':[]}
            unique[row['identity']]['sources'].append(dict(file=filename,sheet=row['sheet'],row=row['row']))
        counts.append(dict(file=filename,rows=len(rows),sha256=hashlib.sha256(data).hexdigest()))
    rows=sorted(unique.values(),key=lambda r:(r['at'],r['key'],r['ordinal']))
    ambiguous=[dict(base=k,at=v[0]['at'],name=v[0]['name'],reason=v[0]['reason'],amount=v[0]['amount'],retained=max(r['ordinal'] for r in v)) for k,v in groups.items() if max(r['ordinal'] for r in v)>1 and k not in resolutions]
    totals=defaultdict(lambda:dict(deposit=0,withdrawal=0,balance=0,entries=0))
    names={}
    for r in rows:
        names[r['key']]=r['name'];t=totals[r['key']];t['balance']+=r['amount'];t['entries']+=1
        t['deposit' if r['amount']>0 else 'withdrawal']+=abs(r['amount'])
    return dict(rows=rows,files=counts,raw=sum(f['rows'] for f in counts),unique=len(rows),duplicates=sum(f['rows'] for f in counts)-len(rows),errors=errors,ambiguous=ambiguous,
        members=[dict(key=k,name=names[k],**v) for k,v in sorted(totals.items())],start=rows[0]['at'] if rows else None,end=rows[-1]['at'] if rows else None)
