import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from voiceguard.simulator import generate,FAMILIES
from voiceguard.engine import audit
from voiceguard.contracts import PolicyBundle


class SimulatorTests(unittest.TestCase):
    def test_seed_reproducible_and_parameterized(self):
        a=list(generate(10,16)); b=list(generate(10,16)); c=list(generate(11,16))
        self.assertEqual(a,b)
        self.assertNotEqual(a[0].call.digest,c[0].call.digest)
        self.assertEqual({x.family for x in a},set(FAMILIES))

    def test_labels_not_in_runtime_input(self):
        for case in generate(10,8):
            self.assertNotIn('expected',case.call.data)
            self.assertNotIn('family',case.call.data)

    def test_independently_specified_scenario_outcomes(self):
        bundle=PolicyBundle.from_json((ROOT/'policies/baseline.json').read_text())
        for case in generate(101,80):
            with self.subTest(family=case.family,call=case.call.data['call_id']):
                result=audit(case.call,bundle,case.context)
                self.assertEqual(next(r['outcome'] for r in result['results'] if r['policy_id']==case.policy_id),case.expected)


if __name__=='__main__': unittest.main()
