"""Independent SQL check for the invoice linkage and payment-block cohorts."""
import csv
import hashlib
import io
from pathlib import Path
import sqlite3
import sys
import zipfile

if len(sys.argv) != 2 or not __debug__:
    raise SystemExit('Use python -B sql_verify.py /path/to/bpi2019.zip')
source = Path(sys.argv[1])
assert hashlib.sha256(source.read_bytes()).hexdigest() == '372b5a15c30f4a21b370db25b1912cc60ad1104d4198cfd34f8aecb2f4c2425a'
db=sqlite3.connect(':memory:')
db.executescript('PRAGMA temp_store=MEMORY; CREATE TABLE source(item TEXT,kind TEXT,ts TEXT,amt REAL,actor TEXT);')
def events():
 with zipfile.ZipFile(source) as z, z.open('BPI_Challenge_2019.csv') as f:
  r=csv.reader(io.TextIOWrapper(f,encoding='iso-8859-1',newline=''))
  next(r)
  for row in r:
   dt=row[21][:10].split('-')
   yield (row[15],row[19],'-'.join(dt[::-1])+row[21][10:],row[20],row[17][:4])
db.executemany('insert into source values(?,?,?,?,?)',events())
db.executescript("""
create table grouped as
select item,
sum(kind='Record Invoice Receipt') ni,
sum(kind='Clear Invoice') nc,
min(case when kind='Record Invoice Receipt' then ts end) i,
max(case when kind='Record Invoice Receipt' then ts end) j,
min(case when kind='Clear Invoice' then ts end) k,
max(case when kind='Clear Invoice' then ts end) l,
min(case when kind in ('Record Invoice Receipt','Clear Invoice') then amt end) a,
max(case when kind in ('Record Invoice Receipt','Clear Invoice') then amt end) b,
min(case when kind='Record Invoice Receipt' then actor end) src,
count(distinct case when kind in ('Record Invoice Receipt','Clear Invoice') then date(ts) end) distinctdays
from source
group by item
having sum(kind like 'Cancel%' OR kind like '%debit memo%' or kind like '%Subsequent%')=0;
create table two as
select item,julianday(date(i)) a,julianday(date(j)) b,julianday(date(k)) c,julianday(date(l)) d
from grouped where ni=2 and nc=2 and distinctdays=4 and a=b and a>0 and i<k and j<l;
""")
row=db.execute('''select count(*),sum(rev),sum(x<>y),sum(min(x,y)),sum(max(x,y)),sum(x),sum(y)
from (select *,b<c rev,(c-a<=30)+(d-b<=30) x,case when b<c then (c-b<=30)+(d-a<=30) else (c-a<=30)+(d-b<=30) end y from two)''').fetchone()
print(row)
assert row==(1022,603,173,972,1145,1010,1107)
result=db.execute('''select count(distinct g.item),count(distinct z.item) from grouped g left join
(select * from source where kind='Remove Payment Block' and actor='user') z
on z.item=g.item and z.ts>g.i and z.ts<g.k and z.amt=g.a
where ni=1 and nc=1 and i<k and a=b and a>0 and src='batc' ''').fetchone()
print(result)
assert result==(6348,1082)
