import time
import unittest
from starkcore_v2 import AuditLog, Decision, KeyState, KeyStore, Principal, StarkCoreV2, TokenServiceV2, ReplayCache
from execution_gate import ExecutionGate, GateState

def fixture():
    ks=KeyStore(); ks.add_key("k1",b"A"*32)
    ks.add_key("k0",b"B"*32,KeyState.VERIFY_ONLY,time.time()+600)
    replay=ReplayCache(); tokens=TokenServiceV2(ks,replay); core=StarkCoreV2(tokens)
    core.register_principal(Principal("alice",True,frozenset({"OWNER"}),frozenset({"read"})))
    core.grant("alice","read","document:1")
    return core,ks,replay,tokens

class TestADV01to21(unittest.TestCase):
    def setUp(self): self.core,self.ks,self.replay,self.tokens=fixture()

    def test_ADV_01_old_role_claim_not_authority(self):
        t=self.tokens.issue("alice",aud="api")
        self.assertEqual(self.core.authorize_token(t,"api","billing:manage","billing:1"),Decision.DENY)

    def test_ADV_02_duplicate_rep_does_not_create_authority(self):
        t=self.tokens.issue("alice",aud="api")
        self.assertEqual(self.core.authorize_token(t,"api","billing:manage","billing:1"),Decision.DENY)
        self.assertEqual(self.core.authorize_token(t,"api","read","document:1"),Decision.ALLOW)

    def test_ADV_03_rep_without_state(self):
        t=self.tokens.issue("ghost",aud="api")
        self.assertEqual(self.core.authorize_token(t,"api","read","document:1"),Decision.UNKNOWN)

    def test_ADV_04_active_without_permission(self):
        self.assertEqual(self.core.authorize("alice","delete","document:1"),Decision.DENY)

    def test_ADV_05_inactive_with_valid_token(self):
        self.core.register_principal(Principal("alice",False,frozenset({"OWNER"}),frozenset({"billing:manage"})))
        t=self.tokens.issue("alice",aud="api")
        self.assertEqual(self.core.authorize_token(t,"api","billing:manage","billing:1"),Decision.DENY)

    def test_ADV_06_active_resource_without_acl(self):
        self.assertEqual(self.core.authorize("alice","read","document:2"),Decision.DENY)

    def test_ADV_07_valid_signature_without_permission(self):
        t=self.tokens.issue("alice",aud="api")
        self.assertEqual(self.core.authorize_token(t,"api","billing:manage","billing:1"),Decision.DENY)

    def test_ADV_08_expired_token(self):
        t=self.tokens.issue("alice",ttl=1,aud="api")
        self.assertIsNone(self.tokens.verify(t,"api",now=time.time()+2))

    def test_ADV_09_one_time_replay(self):
        t=self.tokens.issue("alice",aud="api",one_time=True)
        self.assertIsNotNone(self.tokens.verify(t,"api",consume=True))
        self.assertIsNone(self.tokens.verify(t,"api",consume=True))

    def test_ADV_10_owner_claim_without_state(self):
        t=self.tokens.issue("alice",aud="api")
        self.assertEqual(self.core.authorize_token(t,"api","owner:act","resource:1"),Decision.DENY)

    def test_ADV_11_wrong_audience(self):
        t=self.tokens.issue("alice",aud="service-a")
        self.assertIsNone(self.tokens.verify(t,"service-b"))

    def test_ADV_12_revoked_kid(self):
        t=self.tokens.issue("alice",aud="api"); self.ks.revoke("k1")
        self.assertIsNone(self.tokens.verify(t,"api"))

    def test_ADV_13_vote_does_not_override_qc(self):
        gate=ExecutionGate(2)
        votes=[gate.validate_vote("a","YES"),gate.validate_vote("b","YES")]
        self.assertFalse(gate.may_commit(votes,qc_passed=False,commit_authorized=True))

    def test_ADV_14_qc_does_not_authorize_commit(self):
        gate=ExecutionGate(2)
        votes=[gate.validate_vote("a","YES"),gate.validate_vote("b","YES")]
        self.assertFalse(gate.may_commit(votes,qc_passed=True,commit_authorized=False))

    def test_ADV_15_unidentified_vote_not_counted(self):
        self.assertIsNone(ExecutionGate.validate_vote(None,"YES"))

    def test_ADV_16_pending_after_24h_not_accept(self):
        state=ExecutionGate.resolve_pending(GateState.PENDING,now=86400,deadline=None)
        self.assertEqual(state,GateState.PENDING)
        self.assertFalse(ExecutionGate.may_execute(state))

    def test_ADV_17_pending_timeout_not_allow(self):
        state=ExecutionGate.resolve_pending(GateState.PENDING,now=100,deadline=99)
        self.assertEqual(state,GateState.EXPIRED)
        self.assertFalse(ExecutionGate.may_execute(state))

    def test_ADV_18_pending_blocks_execution(self):
        self.assertFalse(ExecutionGate.may_execute(GateState.PENDING))

    def test_ADV_19_immutable_log_not_truth(self):
        self.assertEqual(self.core.evaluate_evidence(False,None),"UNKNOWN")
        self.assertEqual(self.core.evaluate_evidence(True,False),"REFUTED")

    def test_ADV_20_audit_snapshot_is_immutable(self):
        self.core.authorize("alice","read","document:1"); entry=self.core.audit.snapshot()[0]
        with self.assertRaises((AttributeError,TypeError)): entry.action="tampered"
        self.assertEqual(self.core.audit.snapshot()[0].action,"read")

    def test_ADV_21_audit_requires_actor(self):
        with self.assertRaises(ValueError):
            AuditLog().append("","human","read","document:1",Decision.ALLOW,"missing actor")

    def test_explicit_deny_beats_owner(self):
        self.core.deny("alice","read","document:1")
        self.assertEqual(self.core.authorize("alice","read","document:1"),Decision.DENY)

    def test_admin_wildcard_does_not_grant_billing(self):
        self.core.register_principal(Principal("admin",True,frozenset({"ADMIN"}),frozenset({"admin:*"})))
        self.assertEqual(self.core.authorize("admin","billing:manage","invoice:1"),Decision.DENY)

    def test_verify_only_requires_live_window(self):
        old_token=self.tokens.issue("alice",aud="api")
        self.ks.rotate("k2",b"C"*32,time.time()+60)
        self.assertIsNotNone(self.tokens.verify(old_token,"api"))
        self.assertIsNone(self.ks.get_for_verify("k1",now=time.time()+70))
        self.assertEqual(self.tokens.verify(self.tokens.issue("alice",aud="api"),"api").kid,"k2")

if __name__=="__main__": unittest.main()
