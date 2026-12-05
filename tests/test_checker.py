import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from ptc_reconcile_check import InputError, build_table, evaluate, parse_bytes
from ptc_reconcile_check.core import DATA, TableCopyError, compare_tables, parse_table_csv
from tests.expected import EXPECTED


def household(year=2026, income=30000, aptc=400, **changes):
    doc = dict(tax_year=year, region='48', family_size=1, filing_status='single', household_income=income,
               months=[dict(enrollment_premium=550, slcsp=600, aptc=aptc) for _ in range(12)])
    doc.update(changes)
    return doc

def run(*args):
    return subprocess.run([sys.executable, '-B', '-m', 'ptc_reconcile_check', *args], capture_output=True, text=True)

def ids(result):
    return [f['check'] for f in result['findings']]

class CheckerTests(unittest.TestCase):
    def test_poverty_line_sizes(self):
        for year, region, expected in [(2026,'48',70650),(2026,'AK',88350),(2026,'HI',81290),(2025,'48',68860),(2025,'AK',86110)]:
            self.assertEqual(evaluate(household(year, region=region, family_size=11))['computed']['line4'], expected)

    def test_alaska_hawaii_regions(self):
        for year, size, expected in [(2026,1,[15650,19550,17990]),(2025,1,[15060,18810,17310]),(2026,8,[54150,67710,62300])]:
            self.assertEqual([evaluate(household(year, region=r, family_size=size))['computed']['line4'] for r in ('48','AK','HI')], expected)

    def test_line5_truncates_not_rounds(self):
        result = evaluate(household(stated={'line5':192}))
        self.assertEqual(result['computed']['line5'],191)
        self.assertEqual(ids(result)[:2], ['line5-mismatch','line5-rounded-up'])

    def test_line5_rounded_up_info_only_when_rounding(self):
        for n in (191,193): self.assertNotIn('line5-rounded-up', ids(evaluate(household(stated={'line5':n}))))

    def test_cliff_boundary_2026(self):
        a = evaluate(household(income=62600))['computed']
        self.assertEqual((a['line5'],a['line7'],a['line8a'],a['line8b']),(400,'0.0996',6235,520))
        self.assertEqual(evaluate(household(income=62601))['computed']['line5'],401)

    def test_401_in_2026_blanks(self):
        for aptc in (400,0):
            result = evaluate(household(income=62601,aptc=aptc)); c = result['computed']
            self.assertEqual([c[k] for k in ('line7','line8a','line8b')],[None]*3)
            self.assertEqual(c['months'][0],dict(c=None,d=None,e=None))
            self.assertEqual([c[k] for k in ('line24','line25','line26','line27')],[0,aptc*12,None,aptc*12])
            self.assertIn('over-400-percent',ids(result))

    def test_401_in_2025_uses_0850(self):
        r=evaluate(household(2025,60241)); self.assertEqual((r['computed']['line5'],r['computed']['line7']),(401,'0.0850')); self.assertNotIn('over-400-percent',ids(r))

    def test_table2_2026_regenerates_all_rows(self):
        table=build_table(2026); self.assertEqual(table,parse_table_csv((DATA/'table2-2026.csv').read_text())); self.assertEqual(len(table),167)
        self.assertEqual([table[n] for n in (133,150,200,250,299)],['0.0314','0.0419','0.0660','0.0844','0.0993'])
        self.assertEqual([evaluate(household(income=n))['computed']['line7'] for n in (20000,47000)],['0.0210','0.0996'])

    def test_table2_2025_regenerates_all_rows(self):
        table=build_table(2025); self.assertEqual(table,parse_table_csv((DATA/'table2-2025.csv').read_text())); self.assertEqual(len(table),250)
        self.assertEqual([table[n] for n in (150,151,199,350)],['0.0000','0.0004','0.0196','0.0725'])

    def test_8a_8b_rounding(self):
        for income, a, b in [(30000,1851,154),(30041,1854,155)]:
            c=evaluate(household(income=income))['computed']; self.assertEqual((c['line7'],c['line8a'],c['line8b']),('0.0617',a,b))

    def test_monthly_credit_and_net_ptc(self):
        c=evaluate(household())['computed']; self.assertEqual(c['months'],[dict(c=154,d=446,e=446)]*12); self.assertEqual([c[k] for k in ('line24','line25','line26','line27')],[5352,4800,552,None])

    def test_benchmark_below_contribution_floor_zero(self):
        d=household(); d['months'][0]['slcsp']=100; self.assertEqual(evaluate(d)['computed']['months'][0],dict(c=154,d=0,e=0))

    def test_line26_27_equal_case(self):
        c=evaluate(household(aptc=446))['computed']; self.assertEqual([c[k] for k in ('line24','line25','line26','line27')],[5352,5352,0,None])

    def test_excess_aptc_2026_repaid_in_full(self):
        r=evaluate(household(aptc=500,stated={'line27':375})); c=r['computed']
        self.assertEqual([c[k] for k in ('line27','line28','line29')],[648,None,None]); self.assertEqual(ids(r),['line27-mismatch','repayment-cap-used-after-2025','out-of-scope']); self.assertTrue(r['findings'][1]['message'].endswith('the 2025 Table 5 limit would have been 375'))

    def test_repayment_cap_flag_triggers(self):
        for stated in ({'line28':375},{'line29':648},{'line27':None}): self.assertIn('repayment-cap-used-after-2025',ids(evaluate(household(aptc=500,stated=stated))))
        for doc in (household(aptc=500,stated={'line27':648,'line28':None,'line29':None}),household(2025,aptc=600,stated={'line27':1})):
            self.assertNotIn('repayment-cap-used-after-2025',ids(evaluate(doc)))
        r=evaluate(household(income=62601,stated={'line29':1})); self.assertTrue(next(f['message'] for f in r['findings'] if f['check']=='repayment-cap-used-after-2025').endswith('2025 had no limit at line 5 of 400 or more either'))

    def test_same_household_2025_is_capped(self):
        c=evaluate(household(2025,aptc=600))['computed']; self.assertEqual([c[k] for k in ('line5','line7','line8a','line8b')],[199,'0.0196',588,49]); self.assertEqual(c['months'][0],dict(c=49,d=551,e=550)); self.assertEqual([c['line'+str(n)] for n in range(24,30)],[6600,7200,None,600,375,375])

    def test_2025_table5_bands_and_other_filer(self):
        for income,status,expected in [(30119,'other',750),(30120,'single',975),(30120,'other',1950),(45180,'single',1625),(45180,'other',3250),(60240,'single',None)]:
            c=evaluate(household(2025,income,2000,filing_status=status))['computed']; self.assertEqual(c['line28'],expected)
            if expected is None: self.assertEqual(c['line29'],c['line27'])

    def test_2025_no_excess_lines_28_29_blank(self):
        c=evaluate(household(2025,aptc=0))['computed']; self.assertEqual([c[k] for k in ('line27','line28','line29')],[None]*3)

    def test_below_100_warn(self):
        self.assertIn('below-100-percent',ids(evaluate(household(income=15649)))); self.assertNotIn('below-100-percent',ids(evaluate(household(income=15650))))

    def test_month_mismatch_names_month_and_column(self):
        months=[{} for _ in range(12)]; months[2]={'d':445,'e':446}; f=evaluate(household(stated={'months':months}))['findings'][0]; self.assertEqual((f['check'],f['severity'],f['message']),('month-d-mismatch','error','month 3 column (d): stated 445, expected 446'))

    def test_finding_order_fixed(self):
        months=[{} for _ in range(12)]; months[0]={'e':1}; months[1]={'d':1}
        stated=dict(line4=1,line5=1,line7='0.0001',line8a=1,line8b=1,months=months,line24=1,line29=1)
        self.assertEqual(ids(evaluate(household(income=15000,aptc=500,stated=stated))),['line4-mismatch','line5-mismatch','below-100-percent','line7-mismatch','line8a-mismatch','line8b-mismatch','month-e-mismatch','month-d-mismatch','line24-mismatch','line29-mismatch','repayment-cap-used-after-2025','out-of-scope'])

    def test_input_errors_exit_2(self):
        base=household(); cases=[]
        for key in list(base):
            d=copy.deepcopy(base); del d[key]; cases.append(d)
        for key,value in [('extra',1),('tax_year',2027),('tax_year',True),('tax_year','2026'),('family_size',True),('region',48),('region','ak'),('filing_status','joint'),('family_size',0),('family_size',100),('household_income',-1),('household_income',1000000001),('household_income',False),('household_income','30000'),('months',base['months'][:11]),('stated',[]),('stated',None)]:
            d=copy.deepcopy(base); d[key]=value; cases.append(d)
        for change in ('extra','missing'):
            d=copy.deepcopy(base)
            if change=='extra': d['months'][0]['extra']=1
            else: del d['months'][0]['aptc']
            cases.append(d)
        for stated in ({'line9':1},{'line7':'0.062'},{'line7':'0.06١٧'},{'line5':'191'},{'line28':True},{'months':None},{'months':[{}]*13},{'months':[{'c':1}]+[{}]*11},{'months':[[]]+[{}]*11}): cases.append(household(stated=stated))
        for doc in cases:
            with self.subTest(doc=doc), self.assertRaises(InputError): evaluate(doc)

    def test_root_must_be_object(self):
        for v in ([],None,1,'x'):
            with self.assertRaises(InputError): evaluate(v)

    def test_reader_rejects(self):
        for raw in (b'550.00',b'5e2',b'NaN',b'Infinity',b'-Infinity',b'{"a":1,"a":2}',b'\xff',b' '*1048577):
            with self.assertRaises(InputError): parse_bytes(raw)

    def test_bad_year_exit_2(self):
        r=run('samples/bad-year.json'); self.assertEqual((r.returncode,r.stdout,r.stderr),(2,'','samples/bad-year.json: input error: tax_year must be 2025 or 2026\n'))
        r=run('--json','samples/clean-2026.json','samples/bad-year.json'); self.assertEqual((r.returncode,r.stdout),(2,''))

    def test_cli_clean_sample_exit_0(self):
        r=run('samples/clean-2026.json'); self.assertEqual((r.returncode,r.stdout),EXPECTED['samples/clean-2026.json'])

    def test_cli_bad_sample_exit_1(self):
        r=run('samples/cap-used-2026.json'); self.assertEqual((r.returncode,r.stdout),EXPECTED['samples/cap-used-2026.json'])

    def test_cli_samples_exact_output(self):
        self.assertEqual(len(EXPECTED),6)
        for name,expected in EXPECTED.items():
            r=run(name); self.assertEqual((r.returncode,r.stdout,r.stderr),(*expected,''))

    def test_json_output_shape(self):
        r=run('--json','samples/clean-2026.json','samples/cliff-2026.json'); self.assertEqual(r.returncode,1); data=json.loads(r.stdout); self.assertEqual(set(data),{'exit','files'}); self.assertEqual(set(data['files'][0]),{'file','computed','findings'}); self.assertEqual(data['files'][0]['computed']['line7'],'0.0617'); self.assertEqual(len(data['files'][0]['computed']['months']),12); self.assertIsNone(data['files'][1]['computed']['line7'])

    def test_self_check_exit_0(self):
        r=run('--self-check'); self.assertEqual((r.returncode,r.stdout),(0,'table2-2025: 250 rows match\ntable2-2026: 167 rows match\n'))

    def test_self_check_reports_mismatch(self):
        built=build_table(2026); rows=dict(built); rows[133]='0.0315'; del rows[299]
        self.assertEqual(compare_tables(2026,rows,built),(['table2-2026: line5 133: copy 0.0315, rebuilt 0.0314','table2-2026: line5 299: copy missing, rebuilt 0.0993'],False)); self.assertEqual(compare_tables(2026,built,built),(['table2-2026: 167 rows match'],True))

    def test_table_copy_malformed(self):
        for text in ('','a,b\n133,0.0314','line5,line7\n133','line5,line7\n133,0.031','line5,line7\nx,0.0314'):
            with self.assertRaises(TableCopyError): parse_table_csv(text)

    def test_self_check_rejects_other_arguments(self):
        for args in (('--self-check','samples/clean-2026.json'),('--self-check','--json')):
            r=run(*args); self.assertEqual((r.returncode,r.stdout),(2,''))
