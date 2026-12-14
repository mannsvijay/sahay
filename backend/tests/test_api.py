"""End-to-end API tests through FastAPI + LangGraph in mock mode."""


def chat(client, sid, message, **kw):
    r = client.post("/api/chat", json={"session_id": sid, "message": message, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_health(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["schemes"] >= 60 and r["mock_llm"] is True


def test_full_farmer_flow(client):
    sid = client.post("/api/session").json()["session_id"]
    out = chat(client, sid, "Main 45 saal ka kisan hoon, 2 acre zameen hai")
    assert out["language"] == "hinglish" and out["intent"] == "profile_info"
    assert out["followup_field"] == "state" and out["chips"]
    out = chat(client, sid, "Rajasthan")
    assert out["followup_field"] == "annual_income"
    out = chat(client, sid, "80 hazar saal ka")
    ids = [c["id"] for c in out["results"]["eligible"]]
    assert "pm_kisan" in ids or any(a["id"] == "pm_kisan" for a in out["results"]["almost"]) or any(u["id"] == "pm_kisan" for u in out["results"]["unknown"])
    for c in out["results"]["eligible"]:
        assert c["why"] and c["apply_url"].startswith("https://") and c["last_verified"]
    assert out["disclaimer"]
    # answer the optional follow-ups until done; pm_kisan must become eligible once tax/govt are answered
    answers = {"is_income_tax_payer": "nahi", "is_govt_employee": "nahi", "has_bpl_card": "haan", "residence": "rural",
               "category": "obc", "gender": "male", "education_level": "secondary", "marital_status": "married", "num_children": "2"}
    for _ in range(12):
        if not out.get("followup_field") or "pm_kisan" in [c["id"] for c in out["results"]["eligible"]]:
            break
        f = out["followup_field"]
        ans = answers.get(f, "nahi")
        out = chat(client, sid, ans)
    assert "pm_kisan" in [c["id"] for c in out["results"]["eligible"]]


def test_hindi_widow_flow(client):
    sid = client.post("/api/session").json()["session_id"]
    out = chat(client, sid, "मैं 67 साल की विधवा हूँ, गाँव में रहती हूँ, राजस्थान से, बीपीएल कार्ड है, सालाना आय 30 हज़ार, घर संभालती हूँ")
    assert out["language"] == "hi"
    ids = [c["id"] for c in out["results"]["eligible"]]
    assert {"nsap_ignoaps", "nsap_ignwps", "rj_vridhjan_pension", "rj_ekal_nari_pension", "rj_maa_yojana"} <= set(ids)
    assert all("आप" in c["why"] or "वे" in c["why"] for c in out["results"]["eligible"])


def test_scheme_question_grounded(client):
    sid = client.post("/api/session").json()["session_id"]
    out = chat(client, sid, "PM Kisan ke liye kaunse documents chahiye?")
    assert out["intent"] == "scheme_question"
    assert "pmkisan.gov.in" in out["reply"] and "Aadhaar" in out["reply"]


def test_fake_scheme_refused(client):
    sid = client.post("/api/session").json()["session_id"]
    out = chat(client, sid, "Tell me about the PM Free Scooty Yojana")
    assert out["intent"] == "scheme_question"
    assert "don't have any information" in out["reply"]


def test_out_of_scope_and_greeting(client):
    out = chat(client, None, "What is the weather in Delhi today?")
    assert out["intent"] == "out_of_scope" and "only help with government schemes" in out["reply"]
    out = chat(client, None, "namaste")
    assert out["intent"] == "greeting"


def test_checklist_endpoints(client):
    sid = client.post("/api/session").json()["session_id"]
    chat(client, sid, "I am a 30 year old street vendor in Lucknow, Uttar Pradesh, income 1.2 lakh a year, I don't pay income tax")
    out = chat(client, sid, "give me the checklist")
    assert out["intent"] == "checklist_request" and out["checklist"]
    ids = [c["id"] for c in out["checklist"]]
    assert len(ids) == len(set(ids))
    r = client.get(f"/api/checklist/{sid}").json()
    assert r["checklist"] and r["schemes"]
    pdf = client.get(f"/api/checklist/{sid}/pdf?lang=hi")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    assert client.get("/api/checklist/does-not-exist").status_code == 404


def test_someone_else_and_simple_mode(client):
    out = chat(client, None, "My mother is 72 years old, widow, lives in a village in Rajasthan, BPL card, income 20 thousand a year, homemaker",
               for_someone_else=True, simple_mode=True)
    whys = [c["why"] for c in out["results"]["eligible"]]
    assert whys and all(w.startswith("They qualify") for w in whys)


def test_profile_patch_recomputes(client):
    sid = client.post("/api/session").json()["session_id"]
    out = chat(client, sid, "I am 30, a farmer in Bihar with 1 acre land, income 60000 a year")
    assert out["results"], out["reply"]
    before = {c["id"] for c in out["results"]["eligible"]}
    r = client.post("/api/chat", json={"session_id": sid, "message": "", "profile_patch": {"state": "RJ"}}).json()
    after = {c["id"] for c in r["results"]["eligible"]}
    assert r["profile"]["state"] == "RJ"
    assert any(i.startswith("rj_") for i in after) and not any(i.startswith("rj_") for i in before)


def test_input_validation(client):
    assert client.post("/api/chat", json={"message": "x" * 1001}).status_code == 422
    assert client.post("/api/chat", json={"message": "   "}).status_code == 422


def test_schemes_endpoints(client):
    r = client.get("/api/schemes?level=state&state=RJ").json()
    assert r["count"] == 15
    r = client.get("/api/schemes?category=pension&lang=hi").json()
    assert r["count"] >= 5
    s = client.get("/api/schemes/pm_kisan").json()
    assert s["eligibility_text"]["en"] and s["apply_url"] == "https://pmkisan.gov.in"
    assert client.get("/api/schemes/nope").status_code == 404


def test_voice_mock(client):
    r = client.post("/api/voice", files={"file": ("a.webm", b"fake-audio-bytes", "audio/webm")})
    assert r.status_code == 200 and r.json()["transcript"]


def test_admin_requires_token_and_validates(client, store):
    s = dict(store.get("soil_health_card"))
    assert client.put("/api/admin/schemes/soil_health_card", json=s).status_code == 401
    assert client.put("/api/admin/schemes/soil_health_card", json=s, headers={"X-Admin-Token": "wrong"}).status_code == 401
    bad = dict(s, eligibility={"all": [{"field": "height", "op": "gt", "value": 1}]})
    r = client.put("/api/admin/schemes/soil_health_card", json=bad, headers={"X-Admin-Token": "test-admin-token"})
    assert r.status_code == 422
    r = client.post("/api/admin/schemes", json=s, headers={"X-Admin-Token": "test-admin-token"})
    assert r.status_code == 409


def test_datastore_save_and_verify(tmp_path, store):
    import shutil
    from app.services.data_store import DataStore
    data = tmp_path / "data"
    shutil.copytree(store.data_dir, data)
    ds = DataStore(str(data))
    s = dict(ds.get("soil_health_card"))
    s["benefit"] = {"en": "Free soil test", "hi": "मुफ़्त मिट्टी जाँच"}
    ds.save(s)
    assert DataStore(str(data)).get("soil_health_card")["benefit"]["en"] == "Free soil test"
    v = ds.mark_verified("soil_health_card", "Member A")
    assert v["verified_by"] == "Member A"
    new = dict(s, id="test_new_scheme", level="state", state="UP")
    ds.save(new)
    assert (data / "schemes" / "state" / "test_new_scheme.json").exists()


def test_rate_limit():
    from app.services import ratelimit
    lim = ratelimit.RateLimiter(2)
    assert lim.allow("x") and lim.allow("x") and not lim.allow("x") and lim.allow("y")
