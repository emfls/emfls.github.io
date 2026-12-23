from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def test_high_fever_page_uses_kdca_guidance_and_disclaimer():
    html = read("kor/column/high-fever-myths-children-2026.html")
    assert "참고용 일반 정보" in html
    assert "질병관리청" in html
    assert "38.0℃" in html
    assert "하정훈" not in html
    assert "재검토 2026-12-23" not in html
    assert "재검토: 2026-12-23" not in html


def test_maplestory_m_page_does_not_promise_unverified_thirty_minutes():
    html = read("kor/column/maplestory-m-250-level-union-guide-2026.html")
    assert "<title>메이플스토리M 250레벨·유니온 연동 확인 순서" in html
    assert "30분 컷" not in html
    assert "30분 안에 끝난다고 약속하지 않습니다" in html
    assert '"dateModified":"2026-08-11"' in html


def test_crimson_starter_does_not_promise_500_silver():
    html = read("kor/column/crimson-desert-starter-gear-guide-2026.html")
    assert "500실버" not in html.split("<body", 1)[0]
    assert "붉은사막500실버" not in html
    assert "2026년 3월 19일" in html


def test_medical_pages_drop_unverified_specialist_authorship():
    pages = [
        "kor/column/newborn-jaundice-breastfeeding-2026.html",
        "kor/column/roseola-fever-rash-baby-2026.html",
        "kor/column/sacral-dimple-baby-guide-2026.html",
        "kor/column/toe-walking-autism-children-2026.html",
        "kor/column/pediatric-appendicitis-symptoms-guide-2026.html",
        "kor/column/baby-no-stool-days-newborn-care-2026.html",
        "kor/column/baby-cold-no-sick-family-2026.html",
        "kor/column/baby-formula-after-one-year-2026.html",
        "kor/column/cheese-baby-toddler-guide-2026.html",
    ]
    for relative in pages:
        html = read(relative)
        assert "하정훈" not in html, relative
        assert "참고용" in html, relative
        assert "G-QP5Q67GE5B" in html, relative
        assert "ca-pub-8830524482034754" in html, relative


def test_jaundice_page_keeps_fifth_hundred_contract_and_aap_guidance():
    html = read("kor/column/newborn-jaundice-breastfeeding-2026.html")
    assert "fifth-hundred-ga4-priority-2026-08-11" in html
    assert '"dateModified":"2026-08-11"' in html
    assert "8~12회" in html
    assert "햇볕" in html
    assert "/kor/util/" not in html


def test_cheese_and_otitis_pages_use_official_sources_without_specialist_byline():
    cheese = read("kor/column/cheese-baby-toddler-guide-2026.html")
    otitis = read("kor/column/otitis-media-children-guide-2026.html")
    wedding = read("kor/column/wedding-director-parent-entrance-song-2026.html")
    assert "cdc.gov/listeria/prevention" in cheese
    assert "하정훈" not in cheese
    assert "/kor/util/" not in cheese
    assert "cdc.gov/ear-infection/about" in otitis
    assert "열흘(10일)" not in otitis
    assert "참고용 일반 정보" in otitis
    assert "<title>혼주입장곡 고르는 순서" in wedding
    assert "/kor/util/" not in wedding
    assert "YouTube 자막" not in wedding


def test_palworld_world_tree_page_keeps_review_date_and_in_lane_links():
    html = read("kor/column/palworld-world-tree-holy-water-guide.html")
    assert "검토일: 2026-09-09" in html
    assert "세계수 성수" in html
    assert "/kor/util/" not in html
    assert "kor/util/percent" not in html


FOLLOWUP_YMYL = [
    "kor/column/tv-screen-time-children-parenting-2026.html",
    "kor/column/breastfed-baby-green-stool-warning-checklist-2026.html",
    "kor/column/children-healthy-food-eating-habits-2026.html",
    "kor/column/late-talker-daycare-language-development-2026.html",
    "kor/column/child-probiotics-safety-guide-2026.html",
    "kor/column/child-foreign-object-swallowed-2026.html",
    "kor/column/child-diarrhea-feeding-guide-2026.html",
    "kor/column/childhood-diabetes-prevention-baby-2026.html",
    "kor/column/late-talking-children-speech-therapy-2026.html",
    "kor/column/children-wound-first-aid-guide-2026.html",
    "kor/column/formula-green-stool-baby-2026.html",
    "kor/column/baby-taeyeol-room-temp-bath-water-2026.html",
    "kor/column/fenbendazole-dog-dewormer-anticancer-truth-2026.html",
    "kor/column/baby-moisturizer-proper-usage-2026.html",
    "kor/column/child-dental-care-guide-2026.html",
    "kor/column/child-discipline-essential-must-2026.html",
    "kor/column/child-discipline-mistakes-parenting-2026.html",
    "kor/column/discipline-easy-from-birth-2026.html",
    "kor/column/child-overprotection-parenting-guide-2026.html",
    "kor/column/teaching-children-friendship-skills-2026.html",
    "kor/column/no-child-centered-parenting-2026.html",
    "kor/column/cold-no-treatment-children-danger-2026.html",
    "kor/column/cold-prevention-tips-kindergarten-kids-2026.html",
    "kor/column/corona-child-croup-home-care-2026.html",
    "kor/column/covid-child-fever-management-2026.html",
    "kor/column/covid-emergency-symptoms-children-guide-2026.html",
    "kor/column/early-english-education-warning-2026.html",
    "kor/column/food-poisoning-childcare-tips-2026.html",
    "kor/column/hand-foot-mouth-disease-isolation-quarantine-2026.html",
    "kor/column/meningococcal-meningitis-no-alert-2026.html",
    "kor/column/newborn-skin-taeyal-guide-2026.html",
]


def test_followup_viewed_ymyl_pages_drop_unverified_authorship_and_keep_ads():
    for relative in FOLLOWUP_YMYL:
        html = read(relative)
        assert "하정훈" not in html, relative
        assert "삐뽀삐뽀" not in html, relative
        assert "참고용" in html, relative
        assert "G-QP5Q67GE5B" in html, relative
        assert "ca-pub-8830524482034754" in html, relative
        assert "/kor/util/" not in html, relative
        assert "emfls-eeat-deep-module" not in html, relative
        assert "YouTube 자막" not in html, relative
        assert "유튜브 칼럼" not in html, relative


def test_hfmd_and_discipline_keep_ga4_contracts():
    hfmd = read("kor/column/hand-foot-mouth-disease-isolation-quarantine-2026.html")
    discipline = read("kor/column/discipline-easy-from-birth-2026.html")
    foreign = read("kor/column/child-foreign-object-swallowed-2026.html")
    assert "ga4-priority-2026-08-11" in hfmd
    assert 'data-trust-category="health"' in hfmd
    assert '"dateModified":"2026-08-11"' in hfmd
    assert "질병관리청" in hfmd
    assert "fifth-hundred-ga4-priority-2026-08-11" in discipline
    assert 'data-trust-category="article"' in discipline
    assert "sixth-hundred-ga4-priority-2026-08-11" in foreign
    assert '"dateModified":"2026-08-11"' in foreign


def test_warrior_and_crimson_drop_unverified_exp_and_silver_promises():
    warrior = read("kor/column/maple-planet-warrior-lv60-70-quest-guide-2026.html")
    crimson = read("kor/column/crimson-desert-beginner-tips-2026.html")
    starter = read("kor/column/crimson-desert-starter-gear-guide-2026.html")
    part1 = read("kor/column/crimson-desert-complete-guide-part1-2026.html")
    breeding = read("kor/column/palworld-1-0-breeding-start-checklist.html")
    assert "120~130" not in warrior
    assert "1시간 30분" not in warrior
    assert "퀘스트 창" in warrior
    assert "패치" in warrior
    assert "관련" in warrior
    assert "2026-08-10" in warrior
    assert "예전 기록" in crimson
    assert "게임 화면" in crimson
    assert "2026년 3월 19일" in crimson or "2026-03-19" in crimson
    assert "게임 화면" in starter
    assert "게임 화면" in part1
    assert "이 글의 기준으로 쓰지" not in warrior
    assert "이 글의 기준으로 쓰지" not in crimson
    assert "<title>팰월드 1.0 교배 공략" in breeding
    assert "검토일: 2026-09-08" in breeding
    assert "/util/percentage-calculator/" not in breeding
    assert "/kor/column/palworld-1-0-beginner-first-day-guide.html" in breeding
    fenbendazole = read("kor/column/fenbendazole-dog-dewormer-anticancer-truth-2026.html")
    assert "fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/conners-clinic-616763-11072022" in fenbendazole
    assert "참고용" in fenbendazole
    assert "절세효과" not in breeding


def test_finance_pages_keep_in_lane_calculator_labels():
    allocation = read("kor/column/asset-allocation-strategy-2026.html")
    isa = read("kor/column/isa-account-tax-free-2026.html")
    hub = read("kor/column/index.html")
    assert "한국 실생활·세무 계산기 허브" in allocation
    assert "/kor/util/" in allocation
    assert "/kor/util/kr-year-end-tax-refund-total-simulator-2026-2027/" in isa
    assert "/kor/util/compound-interest/" in isa
    assert "한국 실생활·세무 계산기 허브" in hub


REMAINING_YMYL = [
    "kor/column/child-fever-antipyretics-guide-2026.html",
    "kor/column/baby-cryptorchidism-undescended-testicle-2026.html",
    "kor/column/newborn-bowlegs-genu-varum-guide-2026.html",
    "kor/column/newborn-umbilical-cord-discharge-danger-2026.html",
    "kor/column/cold-antibiotic-use-children-2026.html",
    "kor/column/hip-joint-dislocation-early-diagnosis-2026.html",
    "kor/column/hemolytic-uremic-syndrome-hus-2026.html",
    "kor/column/impetigo-child-skin-infection-2026.html",
    "kor/column/mosquito-repellent-deet-icaridin-ir3535-2026.html",
    "kor/column/premature-baby-care-guide-2026.html",
    "kor/column/child-abdominal-pain-guide-2026.html",
    "kor/column/baby-stranger-anxiety-complete-guide-2026.html",
    "kor/column/uti-children-symptoms-pediatric-2026-2.html",
    "kor/column/tonsil-stone-2026.html",
    "kor/column/dual-income-attachment-parenting-2026.html",
    "kor/column/smartphone-eye-health-digital-2026.html",
    "kor/column/parenting-discipline-early-2026.html",
]


def test_remaining_viewed_ymyl_pages_use_disclaimer_and_keep_ads():
    for relative in REMAINING_YMYL:
        html = read(relative)
        assert "하정훈" not in html, relative
        assert "삐뽀삐뽀" not in html, relative
        assert "참고용" in html, relative
        assert "G-QP5Q67GE5B" in html, relative
        assert "ca-pub-8830524482034754" in html, relative
        assert "광고" in html, relative
        assert "/kor/util/" not in html, relative


def test_remaining_ymyl_pages_cite_official_sources_or_mark_unknown():
    fever = read("kor/column/child-fever-antipyretics-guide-2026.html")
    crypto = read("kor/column/baby-cryptorchidism-undescended-testicle-2026.html")
    cold = read("kor/column/cold-antibiotic-use-children-2026.html")
    premature = read("kor/column/premature-baby-care-guide-2026.html")
    assert "health.kdca.go.kr" in fever
    assert "10~15mg" in fever
    assert "아스피린" in fever
    assert "healthychildren.org" in crypto
    assert "18개월" in crypto
    assert "소아청소년과·소아비뇨 진료에서" in crypto
    assert "기준으로 삼지 않습니다" not in crypto
    assert "항생제" in cold
    assert "질병관리청" in cold or "kdca.go.kr" in cold
    assert "확인하지 못했" in premature or "참고용" in premature


def test_public_column_pages_drop_hajunghoon_and_pippo_branding():
    leftover = []
    for path in (ROOT / "kor/column").glob("*.html"):
        html = path.read_text(encoding="utf-8")
        if "하정훈" in html or "삐뽀삐뽀" in html:
            leftover.append(path.name)
    assert leftover == []


def test_sixth_hundred_rewritten_pages_keep_batch_contract():
    pages = [
        "kor/column/newborn-bowlegs-genu-varum-guide-2026.html",
        "kor/column/cold-antibiotic-use-children-2026.html",
        "kor/column/hip-joint-dislocation-early-diagnosis-2026.html",
        "kor/column/hemolytic-uremic-syndrome-hus-2026.html",
        "kor/column/impetigo-child-skin-infection-2026.html",
        "kor/column/cold-antibiotic-faster-recovery-2026.html",
    ]
    for relative in pages:
        html = read(relative)
        assert html.count("sixth-hundred-ga4-priority-2026-08-11") == 1, relative
        assert '"dateModified":"2026-08-11"' in html, relative
        assert 'data-trust-category="article"' in html, relative
        assert 'href="/kor/column/"' in html, relative


def test_travel_camp_window_keep_in_lane_tools_and_drop_offlane_tax_funnels():
    gapyeong = read("kor/report/camp/gapyeong.html")
    tokyo = read("kor/report/travel/japan-tokyo.html")
    solo = read("kor/report/travel/일본-혼자-여행.html")
    install = read("kor/report/window/windows11-installation-failure-fix.html")
    saranda = read("kor/report/travel/albania-saranda.html")
    assert "/kor/util/camping-packing-checklist/" in gapyeong
    assert "/kor/util/japan-esim-data-calculator/" in tokyo
    assert "/kor/util/japan-travel-packing-checklist/" in tokyo
    assert "/kor/util/japan-esim-data-calculator/" in solo
    assert "/kor/util/japan-travel-packing-checklist/" in solo
    assert "/kor/util/" not in install
    assert "/kor/report/window/windows11-memory-usage-optimization.html" in install
    assert "/kor/util/finance-tax-2026/" not in saranda
    assert "/kor/util/year-end-tax-card-deduction-2026/" not in saranda


CLUSTER_NON_FEVER = [
    "kor/column/baby-birthday-illness-dolchire-complete-guide-2026.html",
    "kor/column/baby-joint-clicking-sound-2026.html",
    "kor/column/baby-salt-intake-danger-pediatrician-2026.html",
    "kor/column/breastfed-baby-green-stool-causes-2026.html",
    "kor/column/child-cold-prevention-kindergarten-2026.html",
    "kor/column/child-headache-parents-guide-2026.html",
    "kor/column/child-hematuria-blood-urine-guide-2026.html",
    "kor/column/child-night-terror-sleep-disorder-2026.html",
    "kor/column/child-nosebleed-first-aid-2026.html",
    "kor/column/child-urticaria-hives-danger-signs-2026.html",
    "kor/column/child-vomiting-reflux-baby-guide-2026.html",
    "kor/column/cold-antibiotic-faster-recovery-2026.html",
    "kor/column/fine-dust-child-health-2026.html",
    "kor/column/fine-dust-pregnancy-birth-defect-risk-2026.html",
    "kor/column/fluoride-varnish-kids-dental-2026.html",
    "kor/column/frequent-colds-children-guide-2026.html",
    "kor/column/infant-torticollis-early-detection-2026.html",
    "kor/column/inguinal-hernia-baby-danger-surgery-2026.html",
    "kor/column/motion-sickness-prevention-treatment-2026.html",
    "kor/column/newborn-eye-discharge-care-2026.html",
    "kor/column/nocturnal-enuresis-bedwetting-child-2026.html",
    "kor/column/peanut-allergy-prevention-baby-food-2026.html",
    "kor/column/protein-intake-40s-muscle-2026.html",
    "kor/column/raise-kids-5percent-less-2026.html",
    "kor/column/raw-fish-sashimi-kids-age-guide-2026.html",
    "kor/column/strabismus-children-early-treatment-2026.html",
    "kor/column/sugar-added-daily-limit-children-adults-2026.html",
    "kor/column/teeth-baby-food-no-relation-2026.html",
    "kor/column/uti-children-symptoms-pediatric-2026.html",
    "kor/column/weight-control-healthy-aging-2026.html",
]


def test_cluster_rewrites_do_not_cite_kdca_fever_on_non_fever_topics():
    leftover = []
    for path in (ROOT / "kor/column").glob("*.html"):
        html = path.read_text(encoding="utf-8")
        if "주제는 「" in html:
            leftover.append(path.name)
    assert leftover == []
    for relative in CLUSTER_NON_FEVER:
        html = read(relative)
        assert "cntnts_sn=6951" not in html, relative
        assert "참고용 일반 정보" in html, relative
        assert "G-QP5Q67GE5B" in html, relative
        assert "ca-pub-8830524482034754" in html, relative
        assert "광고" in html, relative
    salt = read("kor/column/baby-salt-intake-danger-pediatrician-2026.html")
    peanut = read("kor/column/peanut-allergy-prevention-baby-food-2026.html")
    uti = read("kor/column/uti-children-symptoms-pediatric-2026.html")
    fever = read("kor/column/fever-reducer-shortage-ibuprofen-2026.html")
    assert "cdc.gov/infant-toddler-nutrition/foods-and-drinks/foods-and-drinks-to-avoid-or-limit" in salt
    assert "아기 밥에 소금을 더하지 말고" in salt
    assert "이 글의 기준으로 쓰지 않습니다" not in salt
    assert "healthychildren.org" in peanut
    assert "cdc.gov/antibiotic-use/hcp/clinical-care/pediatric-outpatient" in uti
    assert "cntnts_sn=6951" in fever


def test_remaining_columns_drop_specialist_authorship_titles():
    leftover = []
    for path in (ROOT / "kor/column").glob("*.html"):
        html = path.read_text(encoding="utf-8")
        title = html.split("<title>", 1)[1].split("</title>", 1)[0]
        if "전문의" in title or "소아과 의사가 알려" in title:
            leftover.append(path.name)
        if "전문의가 알려" in html or "전문의 완전" in html or "소아과 의사가 알려주는" in html:
            leftover.append(path.name)
    assert leftover == []
    humidifier = read("kor/column/humidifier-safe-use-guide-2026.html")
    circumcision = read("kor/column/circumcision-pros-cons-2026.html")
    social = read("kor/column/child-social-awareness-parenting-guide-2026.html")
    assert "epa.gov/mold/brief-guide-mold-moisture-and-your-home" in humidifier
    assert "30~50%" in humidifier
    assert "healthychildren.org" in circumcision
    assert "소아청소년과·비뇨 진료에서 상의하세요" in circumcision
    assert "이 글의 기준으로 쓰지 않습니다" not in circumcision
    assert "전문의" not in social.split("<title>", 1)[1].split("</title>", 1)[0]
    tongue = read("kor/column/tongue-tie-ankyloglossia-surgery-guide-2026.html")
    assert "fifth-hundred-ga4-priority-2026-08-11" in tongue
    assert '"dateModified":"2026-08-11"' in tongue
    circ = read("kor/column/circumcision-pros-cons-2026.html")
    assert circ.count("sixth-hundred-ga4-priority-2026-08-11") == 1
    assert '"dateModified":"2026-08-11"' in circ


def test_zero_view_travel_camp_window_drop_offlane_util_and_keep_in_lane_tools():
    bahrain = read("kor/report/travel/bahrain-isa-town.html")
    yesan = read("kor/report/camp/yesan.html")
    theme = read("kor/report/window/windows11-theme-creation-guide.html")
    sakai = read("kor/report/travel/japan-sakai.html")
    gold = read("kor/report/travel/australia-goldcoast.html")
    japan = read("kor/report/travel/일본-여행.html")
    assert "/kor/util/" not in bahrain
    assert "/util/" not in bahrain
    assert "/kor/report/travel/weekend-travel-korea-2026.html" in bahrain
    assert "/kor/util/camping-packing-checklist/" in yesan
    assert "/kor/util/percent/" not in yesan
    assert "/kor/util/" not in theme
    assert "fifth-hundred-ga4-priority-2026-08-11" in theme
    assert "/kor/util/japan-esim-data-calculator/" in sakai
    assert "/util/percentage-calculator/" not in gold
    assert "/kor/util/japan-esim-data-calculator/" in japan
    assert "/kor/util/japan-travel-packing-checklist/" in japan
    allocation = read("kor/column/asset-allocation-strategy-2026.html")
    assert "/kor/util/" in allocation


TEMPLATED_YMYL = [
    "kor/column/baby-birthday-illness-dolchire-complete-guide-2026.html",
    "kor/column/baby-fever-management-guide-2026.html",
    "kor/column/baby-green-stool-dont-worry-2026.html",
    "kor/column/baby-joint-clicking-sound-2026.html",
    "kor/column/baby-plagiocephaly-early-treatment-2026.html",
    "kor/column/baby-salt-intake-danger-pediatrician-2026.html",
    "kor/column/breastfed-baby-green-stool-causes-2026.html",
    "kor/column/child-cold-prevention-kindergarten-2026.html",
    "kor/column/child-constipation-diet-guide-2026.html",
    "kor/column/child-febrile-seizure-guide-2026.html",
    "kor/column/child-food-allergy-guide-2026.html",
    "kor/column/child-headache-parents-guide-2026.html",
    "kor/column/child-hematuria-blood-urine-guide-2026.html",
    "kor/column/child-independence-trust-less-help-2026.html",
    "kor/column/child-night-terror-sleep-disorder-2026.html",
    "kor/column/child-nosebleed-first-aid-2026.html",
    "kor/column/child-social-awareness-parenting-guide-2026.html",
    "kor/column/child-urticaria-hives-danger-signs-2026.html",
    "kor/column/child-vomiting-reflux-baby-guide-2026.html",
    "kor/column/circumcision-pros-cons-2026.html",
    "kor/column/cold-antibiotic-faster-recovery-2026.html",
    "kor/column/fever-reducer-shortage-ibuprofen-2026.html",
    "kor/column/fine-dust-child-health-2026.html",
    "kor/column/fine-dust-pregnancy-birth-defect-risk-2026.html",
    "kor/column/fluoride-varnish-kids-dental-2026.html",
    "kor/column/frequent-colds-children-guide-2026.html",
    "kor/column/hand-foot-mouth-disease-children-2026.html",
    "kor/column/hand-foot-mouth-disease-guide-2026.html",
    "kor/column/hepatitis-a-vaccination-guide-2026.html",
    "kor/column/humidifier-safe-use-guide-2026.html",
    "kor/column/infant-torticollis-early-detection-2026.html",
    "kor/column/inguinal-hernia-baby-danger-surgery-2026.html",
    "kor/column/motion-sickness-prevention-treatment-2026.html",
    "kor/column/newborn-eye-discharge-care-2026.html",
    "kor/column/nocturnal-enuresis-bedwetting-child-2026.html",
    "kor/column/norovirus-gastroenteritis-prevention-2026.html",
    "kor/column/parainfluenza-virus-child-infection-guide-2026.html",
    "kor/column/peanut-allergy-prevention-baby-food-2026.html",
    "kor/column/protein-intake-40s-muscle-2026.html",
    "kor/column/raise-kids-5percent-less-2026.html",
    "kor/column/raw-fish-sashimi-kids-age-guide-2026.html",
    "kor/column/strabismus-children-early-treatment-2026.html",
    "kor/column/sugar-added-daily-limit-children-adults-2026.html",
    "kor/column/teeth-baby-food-no-relation-2026.html",
    "kor/column/tongue-tie-ankyloglossia-surgery-guide-2026.html",
    "kor/column/uti-children-symptoms-pediatric-2026.html",
    "kor/column/weight-control-healthy-aging-2026.html",
]


def test_short_ymyl_rewrites_are_not_the_same_template():
    intros = []
    for relative in TEMPLATED_YMYL:
        html = read(relative)
        assert "지금 무엇을 보면 되나" not in html, relative
        assert "확인하지 못한 옛 수치와 전문의 저자 표시는" not in html, relative
        assert "다시 확인한 범위" not in html, relative
        assert "참고용" in html, relative
        assert "G-QP5Q67GE5B" in html, relative
        assert "ca-pub-8830524482034754" in html, relative
        assert "광고" in html, relative
        intros.append(html.split("<h2>", 1)[1].split("</h2>", 1)[0])
    assert len(intros) == len(set(intros))
    salt = read("kor/column/baby-salt-intake-danger-pediatrician-2026.html")
    dolchire = read("kor/column/baby-birthday-illness-dolchire-complete-guide-2026.html")
    assert "cntnts_sn=6951" not in salt
    assert "cntnts_sn=6951" not in dolchire
    assert "cdc.gov/infant-toddler-nutrition" in salt


def test_leftover_specialist_mentions_are_removed_from_public_columns():
    pages = [
        "kor/column/baby-cold-no-sick-family-2026.html",
        "kor/column/baby-formula-after-one-year-2026.html",
        "kor/column/baby-no-stool-days-newborn-care-2026.html",
        "kor/column/breastfeeding-medication-safety-2026.html",
        "kor/column/cheese-baby-toddler-guide-2026.html",
        "kor/column/child-dental-care-guide-2026.html",
        "kor/column/children-fever-reducer-dosage-guide-2026.html",
        "kor/column/flu-free-vaccine-suspension-explained-2026.html",
        "kor/column/hand-foot-mouth-disease-isolation-quarantine-2026.html",
        "kor/column/newborn-jaundice-breastfeeding-2026.html",
        "kor/column/otitis-media-children-guide-2026.html",
        "kor/column/pediatric-appendicitis-symptoms-guide-2026.html",
        "kor/column/roseola-fever-rash-baby-2026.html",
        "kor/column/sunscreen-spf-guide-2026.html",
        "kor/column/toe-walking-autism-children-2026.html",
    ]
    for relative in pages:
        html = read(relative)
        assert "전문의" not in html, relative
        assert "소아과 전문가" not in html, relative
        assert "하정훈" not in html, relative
    dosage = read("kor/column/children-fever-reducer-dosage-guide-2026.html")
    assert "cntnts_sn=6951" in dosage
    assert "체중 1kg당 10~15mg" in dosage
    assert "1~1.5°C 정도를 낮춰주는" not in dosage
    assert "1개월이 지나면 버려야" not in dosage
    hfmd = read("kor/column/hand-foot-mouth-disease-isolation-quarantine-2026.html")
    assert "ga4-priority-2026-08-11" in hfmd
    assert '"dateModified":"2026-08-11"' in hfmd


def test_travel_camp_window_leaves_drop_offlane_finance_hub():
    leftover = []
    for folder in ("travel", "camp", "window"):
        for path in (ROOT / "kor/report" / folder).glob("*.html"):
            html = path.read_text(encoding="utf-8")
            if 'href="/kor/report/finance/"' in html:
                leftover.append(str(path.relative_to(ROOT)))
    assert leftover == []
    bahrain = read("kor/report/travel/bahrain-isa-town.html")
    yesan = read("kor/report/camp/yesan.html")
    theme = read("kor/report/window/windows11-theme-creation-guide.html")
    window_index = read("kor/report/window/index.html")
    freelancer = read("kor/report/window/freelancer-guide-2025.html")
    assert 'href="/kor/report/travel/"' in bahrain
    assert "/kor/util/camping-packing-checklist/" in yesan
    assert 'href="/kor/report/camp/"' in yesan
    assert 'href="/kor/report/window/"' in theme
    assert 'href="/kor/report/finance/"' not in window_index
    assert "/kor/util/finance-tax-2026/" not in window_index
    assert "/util/us-tax-finance-calculators-2026/" not in window_index
    assert "/util/uk-tax-finance-calculators-2026/" not in window_index
    assert "investment-guide-2025.html" not in freelancer
    assert 'href="/kor/report/window/"' in freelancer
    isa = read("kor/column/isa-account-tax-free-2026.html")
    assert "/kor/util/" in isa


def test_remaining_cluster_columns_drop_shared_now_what_block():
    leftover = []
    specialist = []
    for path in (ROOT / "kor/column").glob("*.html"):
        html = path.read_text(encoding="utf-8")
        if "지금 무엇을 보면 되나" in html:
            leftover.append(path.name)
        if "특정 전문의" in html:
            specialist.append(path.name)
    assert leftover == []
    assert specialist == []
    dental = read("kor/column/child-dental-care-guide-2026.html")
    cough = read("kor/column/covid-child-cough-care-guide-2026.html")
    chickenpox = read("kor/column/chickenpox-varicella-vaccine-twice-2026.html")
    hfmd = read("kor/column/hand-foot-mouth-disease-isolation-quarantine-2026.html")
    assert "아이 양치, 첫니가 나면 시작합니다" in dental
    assert "코로나 의심 기침은 아이 상태부터 보세요" in cough
    assert "굉장히 많이 발생" not in chickenpox
    assert "질병관리청" in hfmd
    assert "ga4-priority-2026-08-11" in hfmd
    assert '"dateModified":"2026-08-11"' in hfmd
    assert "G-QP5Q67GE5B" in dental
    assert "ca-pub-8830524482034754" in dental
    assert "광고" in dental


def test_previously_unsourced_ymyl_pages_cite_official_sources():
    joint = read("kor/column/baby-joint-clicking-sound-2026.html")
    headache = read("kor/column/child-headache-parents-guide-2026.html")
    motion = read("kor/column/motion-sickness-prevention-treatment-2026.html")
    eye = read("kor/column/newborn-eye-discharge-care-2026.html")
    strabismus = read("kor/column/strabismus-children-early-treatment-2026.html")
    tongue = read("kor/column/tongue-tie-ankyloglossia-surgery-guide-2026.html")
    independence = read("kor/column/child-independence-trust-less-help-2026.html")
    social = read("kor/column/child-social-awareness-parenting-guide-2026.html")
    five = read("kor/column/raise-kids-5percent-less-2026.html")
    stranger = read("kor/column/baby-stranger-anxiety-complete-guide-2026.html")
    abdomen = read("kor/column/child-abdominal-pain-guide-2026.html")
    premature = read("kor/column/premature-baby-care-guide-2026.html")
    measles = read("kor/column/measles-mmr-vaccination-guide-2026.html")
    hematuria = read("kor/column/child-hematuria-blood-urine-guide-2026.html")
    tonsil = read("kor/column/tonsil-stone-2026.html")
    assert "Hip-Dysplasia.aspx" in joint
    assert "Headaches-When-to-Call-the-Pediatrician.aspx" in headache
    assert "car-sickness.aspx" in motion
    assert "pink-eye-newborns" in eye
    assert "Specific-Eye-Problems.aspx" in strabismus
    assert "tongue-tie-in-babies-how-ankyloglossia-affects-breastfeeding.aspx" in tongue
    assert "fifth-hundred-ga4-priority-2026-08-11" in tongue
    assert '"dateModified":"2026-08-11"' in tongue
    assert "toddlers-1-2-years.html" in independence
    assert "preschooler-3-5-years.html" in social
    assert "toddlers-1-2-years.html" in five
    assert "5퍼센트" in five
    assert "Emotional-and-Social-Development-8-12-Months.aspx" in stranger
    assert "abdominal-pain-in-children.aspx" in abdomen
    assert "going-home-with-your-preemie.aspx" in premature
    assert "cdc.gov/measles/vaccines/" in measles
    assert "예방접종도우미" in measles
    assert "blood-in-your-urine.html" in hematuria
    assert "niddk.nih.gov" in hematuria
    assert "집에서 파내지 마세요" in tonsil
    assert "특정 전문의" not in tonsil


def test_titles_match_unknown_or_sourced_bodies():
    measles = read("kor/column/measles-mmr-vaccination-guide-2026.html")
    cough = read("kor/column/covid-child-cough-care-guide-2026.html")
    homecare = read("kor/column/covid-child-homecare-preparation-2026.html")
    newborn = read("kor/column/newborn-covid-prevention-rooming-in-2026.html")
    tb = read("kor/column/tuberculosis-children-bcg-latent-guide-2026.html")
    je = read("kor/column/japanese-encephalitis-vaccination-warning-2026.html")
    headache = read("kor/column/child-headache-parents-guide-2026.html")
    hub = read("kor/column/columns.json")
    assert "완전 가이드" not in measles
    assert "총정리" not in measles
    assert "홍역 MMR, 미국 CDC 일정과 한국 접종을 나눠 보세요" in measles
    assert "완전 정리" not in homecare
    assert "<title>아이 코로나 재택 준비 | emfls</title>" in homecare
    assert "확인하지 못한 글" not in homecare.split("<title>", 1)[1].split("</title>", 1)[0]
    assert "확인하지 못했" not in homecare.split("<h1>", 1)[1].split("</h1>", 1)[0]
    assert "모자동실이 답이다" not in newborn
    assert "아직도 대유행" not in tb
    assert "충분한 이유" not in je
    assert "아이 두통, 미국소아과학회가 적은 상담·응급 기준" in headache
    assert "대처방안 — 가이드" not in cough
    assert "굉장히 많이 발생" not in hub
    assert "수두 예방접종" in hub
    assert "소아청소년과 전문의가 설명합니다" not in hub.split("chickenpox-varicella-vaccine-twice-2026.html", 1)[1][:500]
    assert "하정훈" not in hub
    assert "삐뽀삐뽀" not in hub
    assert "전문의" not in hub


def test_search_index_titles_match_retitled_pages():
    import json
    pages = [
        "kor/column/chickenpox-varicella-vaccine-twice-2026.html",
        "kor/column/measles-mmr-vaccination-guide-2026.html",
        "kor/column/covid-child-cough-care-guide-2026.html",
        "kor/column/covid-child-homecare-preparation-2026.html",
        "kor/column/newborn-covid-prevention-rooming-in-2026.html",
        "kor/column/tuberculosis-children-bcg-latent-guide-2026.html",
        "kor/column/japanese-encephalitis-vaccination-warning-2026.html",
        "kor/column/child-headache-parents-guide-2026.html",
    ]
    index = {row["url"]: row for row in json.loads(read("data/content-index-ko.json"))}
    slim = {row["url"]: row for row in json.loads(read("data/content-index-ko-slim.json"))}
    for relative in pages:
        html = read(relative)
        title = html.split("<title>", 1)[1].split("</title>", 1)[0]
        url = "/" + relative
        assert index[url]["title"] == title, relative
        assert slim[url]["title"] == title, relative
        assert "굉장히 많이 발생" not in index[url]["title"]
        assert "하정훈" not in index[url]["title"] + index[url]["description"]
        assert "전문의" not in index[url]["title"] + index[url]["description"]


def test_public_listings_match_current_page_titles_and_descriptions():
    import json
    import re
    from html import unescape

    def textify(value):
        return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", value or ""))).strip()

    def page_title_desc(relative):
        html = read(relative)
        title = textify(html.split("<title>", 1)[1].split("</title>", 1)[0])
        match = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content="(.*?)"', html, re.I | re.S)
        desc = textify(match.group(1)) if match else ""
        return title, desc

    index = json.loads(read("data/content-index-ko.json"))
    slim = {row["url"]: row for row in json.loads(read("data/content-index-ko-slim.json"))}
    for row in index:
        relative = row["url"].lstrip("/")
        path = ROOT / relative
        if path.is_dir():
            relative = relative.rstrip("/") + "/index.html"
            path = ROOT / relative
        if not path.exists():
            continue
        title, desc = page_title_desc(relative)
        assert row["title"] == title, row["url"]
        if desc:
            assert row["description"] == desc, row["url"]
        blob = row["title"] + " " + row.get("description", "")
        assert "하정훈" not in blob, row["url"]
        assert "삐뽀삐뽀" not in blob, row["url"]
        if row["url"] in slim:
            assert slim[row["url"]]["title"] == title, row["url"]

    hub = json.loads(read("kor/column/columns.json"))
    for row in hub:
        title, desc = page_title_desc("kor/column/" + row["file"])
        listing = textify(row["title"])
        main = re.sub(r"\s*\|\s*emfls\s*$", "", title).split(" | ", 1)[0]
        assert main in listing, row["file"]
        if desc:
            assert row["desc"] == desc, row["file"]
        blob = json.dumps(row, ensure_ascii=False)
        assert "하정훈" not in blob, row["file"]
        assert "전문의" not in blob, row["file"]


TEMPLATED_UNKNOWN_COLUMNS = [
    "child-development-daily-experience-2026.html",
    "withcorona-basics-vaccine-mask-guide-2026.html",
    "chickenpox-varicella-vaccine-twice-2026.html",
    "premature-baby-care-guide-2026.html",
    "child-abdominal-pain-guide-2026.html",
    "withcorona-child-language-social-development-2026.html",
    "withcorona-child-brain-iq-parenting-guide-2026.html",
    "uti-children-symptoms-pediatric-2026-2.html",
    "tonsil-stone-2026.html",
    "smartphone-eye-health-digital-2026.html",
    "self-learning-brain-child-development-2026.html",
    "parenting-discipline-early-2026.html",
    "parenting-discipline-conviction-2026.html",
    "parenting-all-in-balance-2026.html",
    "no-overparenting-child-self-reliance-2026.html",
    "newborn-umbilical-cord-discharge-danger-2026.html",
    "newborn-bowlegs-genu-varum-guide-2026.html",
    "msg-safety-children-parenting-2026.html",
    "mosquito-repellent-deet-icaridin-ir3535-2026.html",
    "impetigo-child-skin-infection-2026.html",
    "hip-joint-dislocation-early-diagnosis-2026.html",
    "hepatitis-a-outbreak-prevention-2026.html",
    "hemolytic-uremic-syndrome-hus-2026.html",
    "everyday-parenting-matters-most-2026.html",
    "dual-income-attachment-parenting-2026.html",
    "corona-kids-antibiotics-2026.html",
    "corona-fever-children-antipyretic-2026.html",
    "cold-sweat-children-parenting-guide-2026.html",
    "cold-antibiotic-use-children-2026.html",
    "child-self-control-parenting-2026.html",
    "child-needs-self-soothing-parenting-2026.html",
    "child-fever-antipyretics-guide-2026.html",
    "bcg-intradermal-percutaneous-vaccination-guide-2026.html",
    "baby-cryptorchidism-undescended-testicle-2026.html",
]


def test_templated_unknown_column_copy_is_removed():
    import json
    import re

    descriptions = []
    hub = {row["file"]: row for row in json.loads(read("kor/column/columns.json"))}
    for name in TEMPLATED_UNKNOWN_COLUMNS:
        html = read("kor/column/" + name)
        assert "확인하지 못한 옛 수치는 적지 않았습니다" not in html, name
        assert "확인된 공식 안내만 남기고 다시 정리" not in html, name
        desc = re.search(r'<meta name="description" content="(.*?)"', html).group(1)
        descriptions.append(desc)
        assert hub[name]["desc"] == desc, name
        assert "확인하지 못한 옛 수치는 적지 않았습니다" not in hub[name]["desc"]
    assert len(descriptions) == len(set(descriptions))
    assert "확인하지 못한 옛 수치는 적지 않았습니다" not in read("kor/column/columns.json")
    assert "확인하지 못한 옛 수치는 적지 않았습니다" not in read("data/content-index-ko.json")


def test_flu_pages_use_current_official_sources_without_safety_promises():
    qa = read("kor/column/flu-vaccination-qa-complete-guide-2026.html")
    pause = read("kor/column/flu-free-vaccine-suspension-explained-2026.html")
    assert "<title>독감 예방접종 | 2026-2027 국가접종 대상과 공식 안내 | emfls</title>" in qa
    assert "완전 정리" not in qa.split("<title>", 1)[1].split("</title>", 1)[0]
    assert "몽땅 답해드립니다" not in qa
    assert "nip.kdca.go.kr/irhp/infm/goVcntInfo.do?menuCd=134" in qa
    assert "cdc.gov/flu/vaccines" in qa
    assert "불활성화 인플루엔자 3가 백신" in qa
    assert "3~4만" not in qa
    assert "참고용 일반 정보" in qa
    assert "<title>2020 독감 무료접종 일시 중단 | emfls</title>" in pause
    assert "예방접종도우미에서 확인" not in pause.split("<title>", 1)[1].split("</title>", 1)[0]
    assert "백신은 안전, 배송 문제가 원인" not in pause.split("<title>", 1)[1].split("</title>", 1)[0]
    assert "m.ktv.go.kr/program/again/view?content_id=609577" in pause
    assert "nip.kdca.go.kr/irhp/infm/goVcntInfo.do?menuCd=134" in pause
    assert "2026-2027절기 대상과 일정은 예방접종도우미에서 확인하세요" in pause
    assert "백신은 안전" not in pause
    assert "현재 절기 안전을 약속하지 않습니다" not in pause
    assert "전문의" not in pause
    hub = read("kor/column/columns.json")
    assert "독감 접종 Q&amp;A 완전 정리" not in hub
    assert "백신은 안전, 배송 문제가 원인" not in hub


def test_wild_camping_meta_description_is_not_garbled():
    html = read("kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html")
    assert "이날 동선를" not in html
    assert "하천법 제46조" in html
    assert "2027년 3월 18일" in html
    assert "하천법 제46조의2" in html
    feed = read("data/home-feed-ko.json")
    index = read("data/content-index-ko.json")
    assert "이날 동선를" not in feed
    assert "이날 동선를" not in index


OVERCLAIM_TITLES = {
    "msg-safety-children-parenting-2026.html": (
        "MSG 조미료 정말 안전할까",
        "MSG와 아이 식단",
    ),
    "hepatitis-a-outbreak-prevention-2026.html": (
        "A형간염 유행 중",
        "A형간염 접종",
    ),
    "cold-sweat-children-parenting-guide-2026.html": (
        "아이 식은땀 걱정하지 마세요",
        "아이 식은땀",
    ),
    "no-overparenting-child-self-reliance-2026.html": (
        "육아 올인이 오히려 독",
        "자립심과 육아",
    ),
    "bcg-intradermal-percutaneous-vaccination-guide-2026.html": (
        "선택할 때 고려할 6가지",
        "피내용 vs 경피용 BCG",
    ),
}

PROCESS_TITLE_MARKERS = (
    "확인하지 못함",
    "확인하지 못한",
    "공식 창구에서 확인",
    "질병관리청 발표를 확인",
)


def test_overclaim_column_titles_match_unknown_bodies():
    import json

    hub = {row["file"]: row for row in json.loads(read("kor/column/columns.json"))}
    index = {row["url"]: row for row in json.loads(read("data/content-index-ko.json"))}
    slim = {row["url"]: row for row in json.loads(read("data/content-index-ko-slim.json"))}
    for name, (old, new) in OVERCLAIM_TITLES.items():
        html = read("kor/column/" + name)
        assert old not in html, name
        assert "<title>" + new + " | emfls</title>" in html, name
        assert hub[name]["title"].startswith(new), name
        url = "/kor/column/" + name
        assert index[url]["title"] == new + " | emfls", name
        assert slim[url]["title"] == new + " | emfls", name
        title = html.split("<title>", 1)[1].split("</title>", 1)[0]
        h1 = html.split("<h1>", 1)[1].split("</h1>", 1)[0]
        for marker in PROCESS_TITLE_MARKERS:
            assert marker not in title, name
            assert marker not in h1, name
        assert "G-QP5Q67GE5B" in html, name
        assert "ca-pub-8830524482034754" in html, name
    heat = read("kor/column/heatstroke-prevention-summer-guide-2026.html")
    assert "A형간염 유행 중" not in heat
    assert "A형간염 접종" in heat
    assert "질병관리청 발표를 확인" not in heat


def test_wild_camping_tldr_and_faq_drop_unsourced_claims():
    html = read("kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html")
    assert "장비 압수" not in html
    assert "2026년부터 무료 노지캠핑이 불법" not in html
    assert "2026년부터 하천" not in html
    assert "캠핑장 이용 제한" not in html
    assert "사전 허가가 필요한 경우가 많습니다" not in html
    assert "강변에서 야영·취사가 항상 불법인가요?" in html
    assert "하천법 제46조" in html
    assert "2027년 3월 18일" in html
    assert "산림청" in html
    assert "과태료" in html


PARENTING_SHARED_CARD_PAGES = [
    "kor/column/no-overparenting-child-self-reliance-2026.html",
    "kor/column/cold-sweat-children-parenting-guide-2026.html",
    "kor/column/msg-safety-children-parenting-2026.html",
    "kor/column/child-needs-self-soothing-parenting-2026.html",
    "kor/column/child-self-control-parenting-2026.html",
    "kor/column/everyday-parenting-matters-most-2026.html",
    "kor/column/parenting-all-in-balance-2026.html",
    "kor/column/parenting-discipline-conviction-2026.html",
    "kor/column/self-learning-brain-child-development-2026.html",
    "kor/column/child-development-daily-experience-2026.html",
]


def test_remaining_parenting_and_camping_titles_drop_public_overclaims():
    import json

    self_control = read("kor/column/child-self-control-parenting-2026.html")
    brain = read("kor/column/self-learning-brain-child-development-2026.html")
    camping = read("kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html")
    hub = {row["file"]: row for row in json.loads(read("kor/column/columns.json"))}
    index = {row["url"]: row for row in json.loads(read("data/content-index-ko.json"))}
    slim = {row["url"]: row for row in json.loads(read("data/content-index-ko-slim.json"))}

    assert "소아과 육아 이야기" not in self_control
    assert "<title>아이 자기통제 | emfls</title>" in self_control
    assert hub["child-self-control-parenting-2026.html"]["title"].startswith("아이 자기통제")
    assert index["/kor/column/child-self-control-parenting-2026.html"]["title"] == (
        "아이 자기통제 | emfls"
    )
    assert slim["/kor/column/child-self-control-parenting-2026.html"]["title"] == (
        "아이 자기통제 | emfls"
    )

    assert "이건 정말 중요합니다" not in brain
    assert "<title>아이 두뇌 발달 | emfls</title>" in brain
    assert hub["self-learning-brain-child-development-2026.html"]["title"].startswith(
        "아이 두뇌 발달"
    )
    assert index["/kor/column/self-learning-brain-child-development-2026.html"]["title"] == (
        "아이 두뇌 발달 | emfls"
    )
    assert slim["/kor/column/self-learning-brain-child-development-2026.html"]["title"] == (
        "아이 두뇌 발달 | emfls"
    )
    assert "스스로 배우는 두뇌, 이건 정말 중요합니다" not in read(
        "kor/column/procrastination-brain-anxiety-2026.html"
    )
    assert "스스로 배우는 두뇌, 이건 정말 중요합니다" not in read(
        "kor/column/brain-plasticity-neuroplasticity-2026.html"
    )

    title = camping.split("<title>", 1)[1].split("</title>", 1)[0]
    h1 = camping.split("<h1>", 1)[1].split("</h1>", 1)[0]
    assert "불법인가" not in title
    assert "불법인가" not in h1
    assert title == "2026 무료 노지캠핑 허용 확인 — 하천·해수욕장·공원 차박과 2027 하천법 변경"
    assert index["/kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html"]["title"] == title
    assert slim["/kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html"]["title"] == title
    assert "무료 노지캠핑 불법인가" not in read("kor/report/travel/index.html")
    assert "chapark-beach-top.html" in camping
    assert "G-QP5Q67GE5B" in self_control and "ca-pub-8830524482034754" in self_control
    assert "G-QP5Q67GE5B" in brain and "ca-pub-8830524482034754" in brain
    assert "G-QP5Q67GE5B" in camping and "ca-pub-8830524482034754" in camping


def test_parenting_body_cards_are_topic_specific():
    shared = "아이 나이에 맞는 잠, 식사, 놀이, 안전 규칙을 짧게 반복하는 일은 가정에서 흔히 합니다."
    shared_end = "육아 방법은 가정마다 다릅니다. 걱정되는 발달 신호는 검진에서 확인하세요."
    bodies = []
    for relative in PARENTING_SHARED_CARD_PAGES:
        html = read(relative)
        assert shared not in html, relative
        assert shared_end not in html, relative
        assert "tv-screen-time-children-parenting-2026.html" in html, relative
        assert "119" in html, relative
        bodies.append(html.split('<div class="card">', 4)[-1])
        title = html.split("<title>", 1)[1].split("</title>", 1)[0]
        h1 = html.split("<h1>", 1)[1].split("</h1>", 1)[0]
        for marker in PROCESS_TITLE_MARKERS:
            assert marker not in title, relative
            assert marker not in h1, relative
        headings = html.split("<body", 1)[1]
        assert "확인하지 못했습니다" not in headings, relative
        assert "확인하지 못한" not in headings, relative
    assert len(set(bodies)) == len(bodies)
    msg = read("kor/column/msg-safety-children-parenting-2026.html")
    self_control = read("kor/column/child-self-control-parenting-2026.html")
    brain = read("kor/column/self-learning-brain-child-development-2026.html")
    daily = read("kor/column/child-development-daily-experience-2026.html")
    assert "fda.gov/food/food-additives-petitions/questions-and-answers-monosodium-glutamate-msg" in msg
    assert "cdc.gov/child-development/positive-parenting-tips/preschooler-3-5-years.html" in self_control
    assert "cdc.gov/child-development/positive-parenting-tips/infants.html" in brain
    assert "cdc.gov/act-early/milestones/index.html" in daily
    assert "바로 다 들어주지 마세요" not in read("kor/column/child-needs-self-soothing-parenting-2026.html").split("<title>", 1)[1].split("</title>", 1)[0]
    assert "제일 중요합니다" not in read("kor/column/everyday-parenting-matters-most-2026.html").split("<title>", 1)[1].split("</title>", 1)[0]
    assert "아이도 행복하다" not in read("kor/column/parenting-all-in-balance-2026.html").split("<title>", 1)[1].split("</title>", 1)[0]
    assert "정보가 아니라 확신" not in read("kor/column/parenting-discipline-conviction-2026.html").split("<title>", 1)[1].split("</title>", 1)[0]


def test_public_titles_reject_unconfirmed_process_language():
    import json

    hub = json.loads(read("kor/column/columns.json"))
    index = json.loads(read("data/content-index-ko.json"))
    slim = json.loads(read("data/content-index-ko-slim.json"))
    for path in sorted((ROOT / "kor/column").glob("*.html")):
        html = path.read_text(encoding="utf-8")
        if "<title>" not in html:
            continue
        title = html.split("<title>", 1)[1].split("</title>", 1)[0]
        assert "확인하지 못함" not in title, path.name
        assert "확인하지 못한" not in title, path.name
        assert "확인하지 못했습니다" not in title, path.name
        if "<h1>" in html:
            h1 = html.split("<h1>", 1)[1].split("</h1>", 1)[0]
            assert "확인하지 못함" not in h1, path.name
            assert "확인하지 못한" not in h1, path.name
            assert "확인하지 못했습니다" not in h1, path.name
    for row in hub:
        listing = row["title"]
        assert "확인하지 못함" not in listing, row["file"]
        assert "확인하지 못한" not in listing, row["file"]
        assert "확인하지 못했습니다" not in listing, row["file"]
    for row in index:
        if "/kor/column/" not in row["url"]:
            continue
        assert "확인하지 못함" not in row["title"], row["url"]
        assert "확인하지 못한" not in row["title"], row["url"]
        assert "확인하지 못했습니다" not in row["title"], row["url"]
    for row in slim:
        if "/kor/column/" not in row["url"]:
            continue
        assert "확인하지 못함" not in row["title"], row["url"]
        assert "확인하지 못한" not in row["title"], row["url"]
        assert "확인하지 못했습니다" not in row["title"], row["url"]


def test_leftover_review_notes_leave_public_descriptions_and_discipline_titles():
    import json
    import re

    markers = (
        "확인하지 못",
        "이번 재검토",
        "예전 글의",
        "확인되지 않은 유행",
        "삭제했습니다",
        "삭제했고",
    )
    hub = {row["file"]: row for row in json.loads(read("kor/column/columns.json"))}
    index = {row["url"]: row for row in json.loads(read("data/content-index-ko.json"))}
    slim = {row["url"]: row for row in json.loads(read("data/content-index-ko-slim.json"))}

    leftover = []
    for path in sorted((ROOT / "kor/column").glob("*.html")):
        html = path.read_text(encoding="utf-8")
        match = re.search(r'<meta name="description" content="([^"]*)"', html)
        if not match:
            continue
        desc = match.group(1)
        if any(marker in desc for marker in markers):
            leftover.append(path.name)
        if path.name in hub:
            assert hub[path.name]["desc"] == desc, path.name
        url = "/kor/column/" + path.name
        if url in index:
            assert index[url]["description"] == desc, path.name
        assert "확인하지 못한 내용" not in html, path.name
    assert leftover == []

    for relative in (
        "kor/report/camp/cheongju.html",
        "kor/report/camp/seocheon.html",
        "kor/report/camp/jangsu.html",
        "kor/report/camp/buyeo.html",
        "kor/report/camp/goyang.html",
        "kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html",
        "kor/report/it/unity-asset-store-publisher-earnings-70-percent-paypal-bank-250usd-2026.html",
    ):
        html = read(relative)
        desc = re.search(r'<meta name="description" content="([^"]*)"', html).group(1)
        assert not any(marker in desc for marker in markers), relative
        assert index["/" + relative]["description"] == desc, relative

    conviction = read("kor/column/parenting-discipline-conviction-2026.html")
    early = read("kor/column/parenting-discipline-early-2026.html")
    assert "<title>미취학 아이 훈육 | emfls</title>" in conviction
    assert "<title>아이 훈육 시기 | emfls</title>" in early
    assert hub["parenting-discipline-conviction-2026.html"]["title"].startswith("미취학 아이 훈육")
    assert hub["parenting-discipline-early-2026.html"]["title"].startswith("아이 훈육 시기")
    assert index["/kor/column/parenting-discipline-conviction-2026.html"]["title"] == (
        "미취학 아이 훈육 | emfls"
    )
    assert index["/kor/column/parenting-discipline-early-2026.html"]["title"] == (
        "아이 훈육 시기 | emfls"
    )
    assert slim["/kor/column/parenting-discipline-conviction-2026.html"]["title"] == (
        "미취학 아이 훈육 | emfls"
    )
    assert slim["/kor/column/parenting-discipline-early-2026.html"]["title"] == (
        "아이 훈육 시기 | emfls"
    )
    for html in (conviction, early):
        title = html.split("<title>", 1)[1].split("</title>", 1)[0]
        h1 = html.split("<h1>", 1)[1].split("</h1>", 1)[0]
        for marker in PROCESS_TITLE_MARKERS:
            assert marker not in title
            assert marker not in h1

    bcg = read("kor/column/bcg-intradermal-percutaneous-vaccination-guide-2026.html")
    assert "예전에 적힌 경고 문구" not in bcg
    assert "확인되지 않은 유행 수치는 삭제했습니다" not in bcg
    assert "피내용 vs 경피용 BCG 접종: 방식 선택" in bcg
    assert "G-QP5Q67GE5B" in bcg and "ca-pub-8830524482034754" in bcg
    recent = read("kor/report/recent/index.html")
    assert "불법인가" not in recent
    assert "2026 무료 노지캠핑 허용 확인 — 하천·해수욕장·공원 차박과 2027 하천법 변경" in recent


def test_leftover_public_review_notes_are_topic_copy():
    import json
    import re

    leftover_h2 = (
        "확인하지 못한",
        "확인하지 못했습니다",
        "예전에 적힌 경고 문구",
        "이 글이 확인하지 못한 것",
    )
    for path in sorted((ROOT / "kor/column").glob("*.html")):
        html = path.read_text(encoding="utf-8")
        body = html.split("</head>", 1)[-1]
        assert "확인하지 못" not in body, path.name
        assert "예전에 적힌 경고 문구" not in body, path.name
        for heading in re.findall(r"<h2>([^<]+)</h2>", body):
            assert not any(marker in heading for marker in leftover_h2), path.name

    cards = {
        "hepatitis-a-outbreak-prevention-2026.html": (
            "A형간염 접종: 증상과 예방",
            "cdc.gov/hepatitis-a/about/index.html",
        ),
        "tuberculosis-children-bcg-latent-guide-2026.html": (
            "소아 결핵·BCG: 접종과 검사",
            "cdc.gov/tb/hcp/vaccines/index.html",
        ),
        "japanese-encephalitis-vaccination-warning-2026.html": (
            "일본뇌염 접종: 모기 예방과 공식 일정",
            "cdc.gov/japanese-encephalitis/hcp/vaccine/index.html",
        ),
        "chickenpox-varicella-vaccine-twice-2026.html": (
            "수두 접종: 미국 CDC 일정",
            "cdc.gov/chickenpox/hcp/vaccine-considerations/index.html",
        ),
        "measles-mmr-vaccination-guide-2026.html": (
            "홍역 MMR: 증상과 예방",
            "cdc.gov/measles/vaccines/",
        ),
    }
    for name, (heading, source) in cards.items():
        html = read("kor/column/" + name)
        assert heading in html, name
        assert source in html, name
        assert "국내 유행" not in html or "질병관리청 공지" in html or "유행 숫자" in html
        assert "G-QP5Q67GE5B" in html and "ca-pub-8830524482034754" in html

    essential = read("kor/column/child-discipline-essential-must-2026.html")
    hub = {row["file"]: row for row in json.loads(read("kor/column/columns.json"))}
    index = {row["url"]: row for row in json.loads(read("data/content-index-ko.json"))}
    slim = {row["url"]: row for row in json.loads(read("data/content-index-ko-slim.json"))}
    assert "<title>칭찬과 규칙 훈육 | emfls</title>" in essential
    assert hub["child-discipline-essential-must-2026.html"]["title"].startswith("칭찬과 규칙 훈육")
    assert index["/kor/column/child-discipline-essential-must-2026.html"]["title"] == (
        "칭찬과 규칙 훈육 | emfls"
    )
    assert slim["/kor/column/child-discipline-essential-must-2026.html"]["title"] == (
        "칭찬과 규칙 훈육 | emfls"
    )
    assert "아이 훈육 |" not in essential.split("<title>", 1)[1].split("</title>", 1)[0]
    assert "칭찬과 규칙 훈육" in read("kor/column/parenting-discipline-early-2026.html")

    for path in sorted((ROOT / "kor/report/camp").glob("*.html")):
        html = path.read_text(encoding="utf-8")
        for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
            match = re.search(rf'<meta[^>]+{attr}[^>]+content="([^"]*)"', html)
            if match:
                assert "확인하지 못" not in match.group(1), path.name
    recent = read("kor/report/recent/index.html")
    assert "불법인가" not in recent
    assert "2026 무료 노지캠핑 허용 확인 — 하천·해수욕장·공원 차박과 2027 하천법 변경" in recent


def test_leftover_process_copy_tells_readers_what_to_check():
    markers = (
        "다시 정리했습니다",
        "재검토 2026-12-23",
        "재검토: 2026-12-23",
        "기준으로 쓰지",
        "기준으로 삼지",
        "공식 창구",
    )
    leftover = []
    for path in sorted((ROOT / "kor/column").glob("*.html")):
        html = path.read_text(encoding="utf-8")
        if any(marker in html for marker in markers):
            leftover.append(path.name)
    assert leftover == []
    chickenpox = read("kor/column/chickenpox-varicella-vaccine-twice-2026.html")
    hepatitis = read("kor/column/hepatitis-a-vaccination-guide-2026.html")
    kimjang = read("kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html")
    assert "예방접종도우미" in chickenpox
    assert "한국 일정은 예방접종도우미에서 확인하세요" in hepatitis
    assert "확인하지 못했습니다" not in kimjang
    assert "공식 앱과 점포에서 확인하세요" in kimjang
    assert "<title>수두 예방접종 | emfls</title>" in chickenpox
    assert "G-QP5Q67GE5B" in chickenpox and "ca-pub-8830524482034754" in chickenpox
    recent = read("kor/report/recent/index.html")
    assert "불법인가" not in recent
    assert "2026 무료 노지캠핑 허용 확인 — 하천·해수욕장·공원 차박과 2027 하천법 변경" in recent


def test_leftover_public_copy_keeps_one_heading_and_past_kimjang_dates():
    sashimi = read("kor/column/raw-fish-sashimi-kids-age-guide-2026.html")
    five = read("kor/column/raise-kids-5percent-less-2026.html")
    kimjang = read("kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html")
    five_funnel = five.split('id="emfls-opt1-funnel"', 1)[1].split("</section>", 1)[0]
    assert sashimi.count("<h2>생선회 시작 나이</h2>") == 1
    assert "참고용 일반 정보" in sashimi
    assert "공식 식품 안내와 진료에서 확인하세요" in sashimi
    assert five_funnel.count("칼럼 목록") == 1
    assert "아이 스스로 하기" in five_funnel
    assert "5퍼센트라는 비율은 공식 육아 기준이 아닙니다" in five
    assert "참고용 일반 정보" in five
    assert "10월 22일 현재" not in kimjang
    assert "마감까지 6일이 남아" not in kimjang
    assert "이 날짜를 놓치지 않도록" not in kimjang
    assert "예약은 10월 28일까지" not in kimjang
    assert "2026년 10월 22일" in kimjang
    assert "판매처 공지" in kimjang
    assert "49,800원" in kimjang
    assert "29,800원" in kimjang
    assert "35,800원" in kimjang
    assert "공식 앱과 점포에서 확인하세요" in kimjang
    assert "확인하지 못했습니다" not in kimjang
    assert "G-QP5Q67GE5B" in sashimi and "ca-pub-8830524482034754" in sashimi
    assert "google-anno-skip" in sashimi
    assert "G-QP5Q67GE5B" in five and "ca-pub-8830524482034754" in five
    assert "google-anno-skip" in five
    assert "G-QP5Q67GE5B" in kimjang and "ca-pub-8830524482034754" in kimjang
    assert "google-anno-skip" in kimjang
    recent = read("kor/report/recent/index.html")
    assert "불법인가" not in recent
    assert "2026 무료 노지캠핑 허용 확인 — 하천·해수욕장·공원 차박과 2027 하천법 변경" in recent
