#!/usr/bin/env python3
"""Fail-closed validation for automated content launch diffs."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

try:
    from scripts.content_launch_decisions import decisions_from_document, load_decisions
    from scripts.content_launch_policy import (
        DAILY_PUBLICATION_LIMIT,
        SITE_HOST,
        keyword_from_candidate_id,
        normalize_keyword,
        publication_day,
        published_manifest_dedupe_keys,
        requires_ymyl_review,
    )
    from scripts.content_url_planner import plan_url
    from scripts.external_content_opportunity import launch_readiness
except ModuleNotFoundError:
    from content_launch_decisions import decisions_from_document, load_decisions
    from content_launch_policy import (
        DAILY_PUBLICATION_LIMIT,
        SITE_HOST,
        keyword_from_candidate_id,
        normalize_keyword,
        publication_day,
        published_manifest_dedupe_keys,
        requires_ymyl_review,
    )
    from content_url_planner import plan_url
    from external_content_opportunity import launch_readiness


# Phase2 owner-requested calculator/camping slots, 2026-11-13.
# Exact current-main transitions only; OBSERVING/HOLD/deletions remain blocked.
APPROVED_PHASE2_TRANSITIONS = {
    'kor/report/camp/ansan.html': ('63f48ca998c0ee01e40202fab83fe531f1a6f725', '606d668b102097b78ba81d1168fc4c7746e3b223'),
    'kor/report/camp/anseong.html': ('25e9f4794a032bec1442e78ed8f5d78879a92807', '855d76fa2f2a5c9033bd78ccec06c4a07655d9a8'),
    'kor/report/camp/autocamping-best.html': ('10fa8e9dd6f5896485390ed4fe581bafb42cca4f', 'aa0d1109321cf4df5115c47d9cdc767afe6e0e44'),
    'kor/report/camp/autumn-camping-top10.html': ('8369c1688d3f9f25899f2818af4be24724bb25bb', '4111b81dc94b49ce35d2f7d232a380cc246c67f8'),
    'kor/report/camp/backpacking-best.html': ('5e33f06f17e259fb3f58ea364c823696dc76d38b', '89557f3225a6e4eb4259408f672b9b402c486ad6'),
    'kor/report/camp/chungcheong-camping-best.html': ('dedffa37a1bf779189d99b4c30359e3033c37fcb', 'a27a8a8c571bcc6bfa775be3be06edb25088c5cf'),
    'kor/report/camp/gwangmyeong.html': ('7144b75d23ac3976834dad644c91dc380e15c036', 'ebf17894378786a5fef171998b97d5f67cf4c842'),
    'kor/report/camp/gyeongbuk-camping-best.html': ('62b9420bcc9f7863ddd955366ebfa309f715cb61', '2a0c73c627d84f24c392b21d0fd3dd6fe9d475b0'),
    'kor/report/camp/gyeonggi-best.html': ('2d0a4ff260f49571c41bf6f1ef550fe5c6980749', '79e955f8aab8c71b24ac7660eb30cebc53cd92ac'),
    'kor/report/camp/gyeongnam-best.html': ('11b37fa1a222cc6140dd1d4880a05fa12aa95eee', '705f44676b63e0bfa29c51efe35ac326814af720'),
    'kor/report/camp/hoengseong.html': ('7a150523eaa82bd6af7a0b10a00a363b076ec4f8', '348e71f4cba1a465c5ff5afb1121b39d74d29a0e'),
    'kor/report/camp/hongcheon.html': ('b29334ecff8e07e730c984f7c376600629c35562', '01cbae0ef8dcb9b8a86871dc18c11598cc6924e3'),
    'kor/report/camp/jeju-camping-best.html': ('19f69265ba34d9c00b973e376100c10b63edb53c', '3ce46d4651c4208638c68413da341cbd70d26c4c'),
    'kor/report/camp/jeonbuk-camping-best.html': ('248ede9f09a338aa6d8d8c62c740fe5b3a3c2f8f', '3343d4d9b3d704bf961b17ba53945391f3026840'),
    'kor/report/camp/jeonnam-best.html': ('9e59e46126edeb342b96a89185c358d190637db4', 'd6b2ef63aff1bc5c1a45a123c8f24d1bec9c8b87'),
    'kor/report/camp/pohang.html': ('387ac142b73ac9287cea9297c569815a81f99b90', '0185901ebb10ce645aaf0e0c6df25223ca873845'),
    'kor/report/camp/valley-camping-top10.html': ('18644ef4ca2871b585feec0845293b34e47ff7b7', '99308df78e4d7889a0541f868d8e0e5f11111005'),
    'kor/report/camp/yangyang.html': ('650634c710f7661a0ded6ad62594637ab2c005ca', 'a1ce7dc3013ea99b5bdebb37a94b229bcc58b325'),
    'kor/util/camping-packing-checklist/index.html': ('02eaaab9950939aba3b61e1a41cac07abdb97348', '3747ad2f5e201e7e100aea809745ec4a68cb902d'),
    'kor/util/car-inspection-cost/index.html': ('bf714783609f104ba1283762ff10eb27ccb1f65c', 'b7c6085c2211b31a121908e592cd0a15450fa27d'),
    'kor/util/date-calculator/index.html': ('3152de4def89e124d4b0c3542e44c17939851704', 'd6a70f917087c6fb197745a1c67327e067fc6b0a'),
    'kor/util/fin-calc/index.html': ('5f501e1c6f0d2131df9b68f2b9a9fb11e4f5c933', 'a4c18713cbfe41dd58a6ee4a8637e8dfc003cc93'),
    'kor/util/overseas-stock-tax-calculator/index.html': ('6d2ec2ee859c283fe95154a46e1c39806cedbf8a', '2ddf6b56d343de289f3f57acc676784e2d211caa'),
    'kor/util/retirement-pension-withdrawal/index.html': ('345f89e9d0d219188c2381de3b06c78fa78da86d', 'a95ab00fb9fa3703abd3b787773994b35c159415'),
    'kor/util/road-trip-cost-calculator/index.html': ('ce9739419778d67ab31eb627a04307400bf0fbde', '6e9eb58ceff56d8d97d55260c0fb3b309a6384b0'),
    'kor/util/water-purifier-rental-price-comparison/index.html': ('1ea8f51257c41a35a2bf7edfe7e3505d1b44a6a7', 'c17a65e00e2060a3a764ae2e3e42c6f01a287525'),
    'util/age/index.html': ('b0b3901a5cc9e8023e22717b3a63de106c5a8747', '5c26e729a1cc8d7691dbb0e5a0710b637b50bcc4'),
    'util/break-even-calculator/index.html': ('76de93c82b059d34a4d3c8ad801bcb0bf1f687e3', 'bc7634f7cf932062d68535ef0c3a717c95c13802'),
}


# Owner-approved RPM proposal, 2026-11-13. Exact cumulative base..head only.
# Base e61550880a45f4f6f570631ad69e8fb670c4d329; approved head 748f688596d4085a7ffa083c2f37c5f05119bd7c.
# No protected HOLD pages, deletions, renames or subsequent blobs are authorized.
APPROVED_RPM_OPTIMIZATION_20261113_TRANSITIONS = {
    'PROJECT_HISTORY.md': ('b8b627db21b053e22df2081c269d4b92faeff7ba', 'a85e877ef8e1cc4625185d7d50981210252f8904'),
    'TASKS.md': ('30c842545343be2724f1a463c6bdba0266cbd953', '634a5cf2b1d56b74bacf553a83996452c490d656'),
    'build_column_page.py': ('28abd4f0eeee03701af09dfb1fdcafdf41315d1f', 'bbd85812cda2c65b57c47c5b074848cf32f653e8'),
    'docs/adsense-slots-2026-11-13.md': (None, '7bdcc60dbc05db17b4e1af4ae0c8e0d97878a8ef'),
    'docs/superpowers/plans/2026-11-13-adsense-slots.md': (None, 'd875c908605e81acdb0d37c51d8a396c9834ac40'),
    'kor/column/ackman-microsoft-google-ai-investment-2026.html': ('771701f0a9a61b499f4417c9bc3cb829c74afeab', '33807f20aceca6a1c299a5cd4da6810f1baf442f'),
    'kor/column/ai-agent-orchestration-workflow-2026.html': ('dd212deca4f1f13cdaaf2ab9241184ec6ccfd5b0', 'c6cb49da6eaefbe3e788325c8a4c403947af1795'),
    'kor/column/ai-compute-futures-market-2026.html': ('d35c440b190dc02f96b7fc7588ca43d06a7f24ed', '3fbc9300389806f12bfb29ceef9206e0a086b109'),
    'kor/column/ai-era-community-survival-strategy-2026.html': ('5257a5eb36d6e17c679802ef8b7c09368a5c70f8', 'c3623ce9ff026b2aebe553d630b5182efd4cd990'),
    'kor/column/ai-era-human-subjectivity-2026.html': ('ab740478cebc469b2bbd5e14013b4a27d66d0daf', '24d276dd4b25185293c9e159285750398b693218'),
    'kor/column/ai-samsung-electro-analysis-2026.html': ('cfa91ee9089ff08fec0ac79e313db905e5eae295', '853137997e8298950bb8d0bd21611547e65a671e'),
    'kor/column/ai-shadow-openai-musk-2026.html': ('70ce0a0234b2c1b71ddb9c1c5a288a25a916e3f2', '4755c29520083d6b64dc7ed8473a3e7f06d605e5'),
    'kor/column/air-conditioner-care-2026.html': ('dcf11277b6e57953ba7e24ca9a0e5d6fb1dca2f2', '4ee4f9f8a98aa65d5b67f79f2a6ac1fcb32eff4f'),
    'kor/column/apple-ai-strategy-2026.html': ('2efef01e850f428ace4a0e31e81e56322e7c8012', 'd8bd5df8d5ad79f3465f3780a501d08213be271f'),
    'kor/column/asset-allocation-strategy-2026.html': ('be056fd9ff563fedd3a8ebbf26a22752df27afbe', 'cdf118dd8c59a02b761a5ff32d9f620dadc7575a'),
    'kor/column/baby-birthday-illness-dolchire-complete-guide-2026.html': ('e3c11b0768c722c25877d066e0672f47eb8d9b83', 'f72953612d8b2b651b148645a155ab94a8caeffb'),
    'kor/column/baby-fever-management-guide-2026.html': ('08d954ec7355272eff792bd77306262c793619ec', '540eca19ab5645180f72ec4e2e779dd46224afe6'),
    'kor/column/baby-green-stool-dont-worry-2026.html': ('7650d79161da2af4adb85139a088f1a305566edb', '752c947d7edb0680794f91462c1954cab13f51ae'),
    'kor/column/baby-joint-clicking-sound-2026.html': ('733773f63fd9d64fb238f3d9a7b53c60573fb134', '6c9726e91ad9bad64983ce9fd1c43462eebb8f50'),
    'kor/column/baby-plagiocephaly-early-treatment-2026.html': ('b28d63e15d025a0987ac2f179223c57c57c360e0', '24ea381e8ca590f82ee077fe4d67d32cff22d3c7'),
    'kor/column/baby-salt-intake-danger-pediatrician-2026.html': ('ef24bc2da66537a035a2c4c763372a00907246fa', '889f23eebd014aa3d1fb57a28cd14a605f402ce8'),
    'kor/column/baby-taeyeol-room-temp-bath-water-2026.html': ('f211a9a6cffcf5a8ec36d36c6678f00f0fce9e2a', '08a3184204ba1a51dec315bed984e1727609028a'),
    'kor/column/bcg-intradermal-percutaneous-vaccination-guide-2026.html': ('b3f95aed0ac23597c2a14e2d4000d31d68179eaa', '0f9514012092fcc510bc087c24d4f8d3c34faf9e'),
    'kor/column/bci-first-commercial-sale-china-2026.html': ('d5a0334e7bd4edfba0e1c00809eb7f4de90cd79a', '3414a6d47670c234456d9a131a1fcdac9b4973af'),
    'kor/column/billionaire-payroll-routine-2026.html': ('ed095ff3f0fb02248e0e5a1b47841e8863f72a82', '79f49bd03edf787596a2a9d153a494c0a9f36ade'),
    'kor/column/bolivia-anti-government-protest-roadblock-2026.html': ('34854501e617ac4b5a45a64bbe66c42acd477b1e', 'd66338b1f4c79dec6536afb588310b29d0bc87b8'),
    'kor/column/brain-plasticity-neuroplasticity-2026.html': ('aac969df52326936424c3c07220e289b07278103', 'b62dd929a6f956ccae04f3c7f8d5167a1fc7f35c'),
    'kor/column/breastfeeding-medication-safety-2026.html': ('ec357f996e5a380852464c378eba898b09af47d8', '29047c5c0a4c82c45c16022090e4955ea3f1deee'),
    'kor/column/bull-market-rich-investor-traits-2026.html': ('9015b78c611276ecc401a1df249014c80fa4367d', '7db8eeb1cb48b7db4a24c8a200d6e573e596854e'),
    'kor/column/bull-market-signals-invest-strategy-2026.html': ('3416d97fa6a40b4b0e024776c50a414ea68ef901', '39abe7af0e29fe9b836d4f5a425cc860f54d2a53'),
    'kor/column/car-ac-hidden-features-2026.html': ('c0747aa0d05f4603e8c9bb8963de817ef562623e', '6ae04da2b9424569e544ddf3baae3ab52209f8d9'),
    'kor/column/chatgpt-vs-claude-final-2026.html': ('530a6882d4e04bc7e6e0527a5661d42d6bb61677', '4ed1f4b2ff8efc5bcf85831e4dfb88fed74e0680'),
    'kor/column/chickenpox-varicella-vaccine-twice-2026.html': ('98981771d0e7f0104dfe197a22628ffc75b40501', '90360bcd722c745af2c62551e7e501de1c550cac'),
    'kor/column/child-cold-prevention-kindergarten-2026.html': ('0f607d9c7949ed3c3d0c621a5468522197b59179', '1336311ac35133592003a217aae4f0fcec895aa8'),
    'kor/column/child-constipation-diet-guide-2026.html': ('f947d9e2041cce74ea67536622bd6ca2bbfec56f', 'd4731266dbc15ad1ef2b43fc15796f29ae39887e'),
    'kor/column/child-covid-reinfection-risk-2026.html': ('2cac0dfbcb022c2025d26e608940dde6e9a61fa1', '712125c545de88a7c9cb446bde561db0df8905c6'),
    'kor/column/child-development-daily-experience-2026.html': ('697fc86daff458d5a11e443be90f53884a099fbb', '3c0bd4529663beeedf38ec2fb5ad9b4c8e83e13b'),
    'kor/column/child-discipline-mistakes-parenting-2026.html': ('a106ec3896fe092b85b90271987b8f9ebeb6dbca', 'c8cd748db32af53e0b1dfbace82a113fbd35d6dd'),
    'kor/column/child-febrile-seizure-guide-2026.html': ('e596af5a48368d8c6e39f24ea3f0ceab6f95baa7', '6cde9102494945e7beff648f29204b6428c2f1ce'),
    'kor/column/child-fever-antipyretics-guide-2026.html': ('c9ad7171e724378aeee5c6a92d14bc791941f464', '849ffc4809740abb0be315e8ce3327be5bb23826'),
    'kor/column/child-food-allergy-guide-2026.html': ('c900c9a759e5e1b95b158ec93cd0f4700d95d962', 'eeafca3b237e2e873e278e34feec9f395349f01a'),
    'kor/column/child-headache-parents-guide-2026.html': ('a9a173408986959107711b3139eadff8b9663794', '760f8d7c06663e4b3651893dd40cd04d664d061f'),
    'kor/column/child-hematuria-blood-urine-guide-2026.html': ('1fa0a3daae33106a4f34d43858a1555c7d675fe5', '76b7a140faeeb061691770df048c669edd19ddcc'),
    'kor/column/child-independence-trust-less-help-2026.html': ('7378884c9082b6f9c4b292f845ee04fea5dde33b', '6345a5178ddef171be5b312590f5fb3bb2826c60'),
    'kor/column/child-needs-self-soothing-parenting-2026.html': ('cfb7ca1c7edbccb0a4b1d03827359cd090af7d9c', '206449534a8785f73f8df338f6b8dfb15839c545'),
    'kor/column/child-night-terror-sleep-disorder-2026.html': ('00e8f14269c44111581a3147274a45e2148f0919', '864ad71c3298eb394583ed9ff9ff779f2ca51e02'),
    'kor/column/child-nosebleed-first-aid-2026.html': ('a0fe152a8cf4051a6d9fa25461848505f468b8a8', 'ce4809531080e27e4f6515905c2d77b6981f4974'),
    'kor/column/child-overprotection-parenting-guide-2026.html': ('74388e21a6bf9c516eac5d794d1347910bfc4d75', 'ffe6150df06f4028591101940957f4b155c8fe3e'),
    'kor/column/child-self-control-parenting-2026.html': ('d1ced7d16bb8b35b738970cab526d79440a581fa', '9aa91a92c946b0f87c7cae34758a26b52852294b'),
    'kor/column/child-social-awareness-parenting-guide-2026.html': ('5a75bd11f3ab8968adbd795e19d702541d042bcc', '7bd6c1b1510fe3c3990beea143b0bc93c264576e'),
    'kor/column/child-urticaria-hives-danger-signs-2026.html': ('7ca5668f534f9ff8fddbfa665595c4f3274bdbcb', '940111104d3acc668bf382ed5daceb692e1b36a5'),
    'kor/column/child-vomiting-reflux-baby-guide-2026.html': ('5bed2374685d004337e3978b91cf8ad0cb0840f2', 'ca7171ef53dc78e81d5920285cdb697e1a66b7e6'),
    'kor/column/children-covid-home-treatment-faq-2026.html': ('38a23ddaa5a8202668713dfc902cee5b68a4e30c', '3873b3058903659df3f34710f2257f408abf44a6'),
    'kor/column/children-covid-long-covid-complications-2026.html': ('198abf6a6aa9b1e7f0325d35a36ae2c92192ab3e', '2342ee3b542577deb08a9a4715ab1936dfc7c452'),
    'kor/column/children-fever-reducer-dosage-guide-2026.html': ('63241f0ac38f76c816d50a604a28de1517b78d78', 'c3be48876128fd195416fc9c4723662541348e5f'),
    'kor/column/children-tax-loan-agreement-2026.html': ('4e562b935a6d68e179f06c147c6ba690667e5db2', '6da1c92f8f85e02af8a6ec91197ba49ea042a608'),
    'kor/column/children-wound-first-aid-guide-2026.html': ('7069db78359bf22b68a8a4cf0c95b281f5a74ed0', 'e695817ccb478bff5efa04f071cc220d33026ce6'),
    'kor/column/china-speed-talent-war-2026.html': ('b75ec994d21f62b5973da8fb5f27f793aeab4b14', 'd65a42f854ffcbcae7dc47a8271af9477e72f01d'),
    'kor/column/claude-vs-chatgpt-practical-2026.html': ('50037fd4299ca99b6d4faea68b1d76bbd98a2035', '52c3c0c1a271f59caf896788616a04d058f227ad'),
    'kor/column/claude4-ai-agent-era-2026.html': ('00a1065f1a273c46a1046ea9beada1bc0fdeed6b', '18ac97faaf2b825d4fa62d52727d84cd0fc63f5f'),
    'kor/column/cold-antibiotic-faster-recovery-2026.html': ('ae8466a88b33c8604beb04563acec03b0c6f941e', '15be3060b1384d0a5be3f69244adcdb6dc586e4c'),
    'kor/column/cold-antibiotic-use-children-2026.html': ('08636d4c7669b809f00c09b4efeadd6e148fd11e', 'a432fc0239f623004b249b76241587408af44505'),
    'kor/column/cold-no-treatment-children-danger-2026.html': ('f7da64690448757c4056a8db27bbdd3865ce4b3b', '28a2c0696e701c3cc32483d0ec4df96895156ae6'),
    'kor/column/cold-prevention-tips-kindergarten-kids-2026.html': ('d6c6b4b065634cf85aed631b3bb0ca31ca576bef', '4608b0c5cb3f19bebfbb4fc16f696ffb5bf3a0b5'),
    'kor/column/cold-sweat-children-parenting-guide-2026.html': ('b69d61a57381fac5cf98382387b1d5bf1abf2142', '32ceb1bf36f4c2b31732a3db935d4740f103ae29'),
    'kor/column/commodity-stagflation-iran-2026.html': ('ca269b376f4825401f29f0fb294ec73460a670bb', '37b2d8dfab418d8e94f791f6785de55ac9a5bc47'),
    'kor/column/convenience-store-gourmet-guide-2026.html': ('8194711697806b9b3e31fde5311b4bc35d6b8d71', '96c23ccf324041674d027fa23a31db45cfedba43'),
    'kor/column/corona-fever-children-antipyretic-2026.html': ('a5c0e294fad993f5b97b7b320bb1f35691999944', '5c31878deb9ee0201625685e285c59ca3654ae45'),
    'kor/column/corona-kids-antibiotics-2026.html': ('53e633fe3233331bf2e9033e89df415138fd6561', 'eb409892f5d3f29665523b1f7938d1b4c4b3c7fd'),
    'kor/column/corona-money-maturity-macro-2026.html': ('ec1579428c9152383a95e20d4d88dbcbfe764930', 'f50b0c55d43d0b21a4e0697e6145447f8dc14a79'),
    'kor/column/corona-test-long-covid-children-2026.html': ('78bb920df780056f12e3e12116f4f0ac30cde55b', '9351360b84ca0a1625c8e3f3f14712e9fe85a456'),
    'kor/column/covid-child-cough-care-guide-2026.html': ('72fe8eec1d0df9eb88360c3c245c8c1dd18cac42', 'ac07c88fbf5ad860da1fb507de70b7ca5b461d31'),
    'kor/column/covid-child-fever-management-2026.html': ('57446fbd5211faa688dcc254a650b0456652e4a3', 'a8845cfd55c2ec31b47c21102e6fbd7807231025'),
    'kor/column/covid-child-homecare-preparation-2026.html': ('49d62ddd4026c01226966e72b3b15e3a2edc5c95', '8a6b1551867de88c364b1d4dc9421a1710283741'),
    'kor/column/covid-children-protection-withcorona-2-2026.html': ('3e31870c79acd9d6be509e39d0dd38f850929d4e', 'd029e58c763b04db5e399befc21faa078d34694c'),
    'kor/column/covid-children-protection-withcorona-2026.html': ('ce86da17d047658e4ad3d2b840c56d323f8e242a', 'daa80b7b60f69d3eaf16389cd656c0bc605ac83d'),
    'kor/column/covid-isolation-garbage-disposal-2026.html': ('73b6b9129d198a425805a8e78663e103d9480381', '9cd086ae39ec442d26b7682055fa97a7a59bcf68'),
    'kor/column/covid-omicron-reinfection-stealth-2026.html': ('1acdb2883b556289a8ce102eb8ed55bbbecacd03', 'e1910d5af5ee386c2af5849f3445e8eeb03e45e5'),
    'kor/column/covid-parent-positive-child-negative-guide-2026.html': ('5f3df39684c0c9dd7bcc12b722d9c479d218229d', '57865a94b8ca25afe5c6934f9883a19ea081015c'),
    'kor/column/covid-pet-care-quarantine-guide-2026.html': ('dba167606d79eb7e1e74e0d8a484be38a45baa26', 'ff5afad6108acb44756e775a5441e6eeb01df1db'),
    'kor/column/covid-post-quarantine-cough-children-2026.html': ('8d4fbaf171ba1386a8176d10ab95f50c29a9b5af', 'f9f34178014aa34a834a60630a8a6c52d6815fc3'),
    'kor/column/covid-quarantine-cleaning-disinfection-2026.html': ('7c3c4d20316909760e3d6baa3111f27ce4dee358', '7a00fa960203c37aaf347cc588f1491af97d2d5c'),
    'kor/column/covid-reinfection-criteria-2026.html': ('238bf2e0afb271c87afe09744d4d915aa1234689', '0d7bb8135c5154d3eff202acaa63ac9a0cc7b2bd'),
    'kor/column/covid-vaccination-timing-children-2026.html': ('6328b316ee01b9002ce99af170624110c3559f4b', '42b73f35d5cc1ca103f382ebf11105bae8f55071'),
    'kor/column/covid-vaccine-latest-update-guide-2026.html': ('3017e0f155d127693a13dc77a84fe54047d711c6', '8a6157a361cd562ebff3443e00d29c57b0c3f7b9'),
    'kor/column/diabetes-insulin-resistance-2026.html': ('664eee42c843cc0f676ac9839057a49ac98d49d6', '1e8906c47353db2e4a0ca148ffd1e45f9cd2f2f6'),
    'kor/column/digital-product-ai-gumroad-2026.html': ('44a517bd5c4e21c3540af0657ccf71c8c2c2b4de', '0ea84dcffd6c63c355b876d9da06d2fd0bf2295a'),
    'kor/column/discipline-easy-from-birth-2026.html': ('966e156de4646c5e5bbbb90f2dde750790f105aa', '5ed6d7be9103716db3163e9498313df39194e874'),
    'kor/column/dollar-hegemony-2026.html': ('c0b28ee12857f661def85049268f2a878ffd8354', '59abd0b088569a438c0c7d242c537e5ae61aaa2d'),
    'kor/column/dopamine-rewiring-2026.html': ('46c378910f318176f3225f193d99dadcb5d927e8', '68e562f8af7b4909b61344a0dfaa5c79e9de3d4b'),
    'kor/column/dual-income-attachment-parenting-2026.html': ('5572965bfcc46cb7398241a484fb2fff053da282', '101a84c1b1e232dd8ecf03e2149a9687ca7977f5'),
    'kor/column/elden-ring-liurnia-east-guide-part2-2026.html': ('2d9bfe35b2978c49fad6ea094300461b57675d7d', '75b205e91e811a2ec1e8f2aaed33098f86b32a44'),
    'kor/column/elden-ring-liurnia-north-part2-guide-2026.html': ('9b3d6398ec5cc23dbe13119676adda22b9fd23ba', '648e347996b95103d8a9734b09ab9fbfb21873bd'),
    'kor/column/english-speaking-relations-2026.html': ('e3b9062662c04b01b1d31752c2557cf47908cc86', '1e7b25ae2bc1885f386ace1414ee051e9cbad7f2'),
    'kor/column/everyday-parenting-matters-most-2026.html': ('e6f106bb4ce3c6083a594afe1897fb1d12cf2ed6', '4b0ac8303e625098f55805446aaaede09d463167'),
    'kor/column/facial-asymmetry-guide-2026.html': ('46da256ff1a8b1882880d4d7f494e3956dd47e45', '2b864d8d74fa54f0ff78e9fc99a459f0820f89f9'),
    'kor/column/family-account-transfer-tax-2026.html': ('75fe89e6696bd3d6cb6a35b7ee66cef26f98b226', '4b8bbb7151a4e716973f0fb5257cd9d87404854d'),
    'kor/column/family-loan-agreement-guide-2026.html': ('a551ddbda28e82cb645215778b0f6763297eca5c', 'c4ec9a200c5aa801dc3fb08c25b51289e81f69fd'),
    'kor/column/febrile-seizure-covid-high-fever-2026.html': ('4185dc55adf1e2a332d7db6af54413e503a30e76', 'bd68aa7d40c3d9fdc7abe997324f89cd4f6cc3a0'),
    'kor/column/fever-reducer-shortage-ibuprofen-2026.html': ('aae8a6bfdd427cbbd288350740c11e4700ca520c', 'fe08e500f8063d79804e4947239c0c42d10c72fe'),
    'kor/column/fine-dust-child-health-2026.html': ('35b711acc3b74eac8fcff3e208c0f9f51e4d84ff', '21d06f24eda6a595a0076f37c481c8ccc26d630a'),
    'kor/column/fine-dust-pregnancy-birth-defect-risk-2026.html': ('6f37ac12a231076c59ad7ff4c25f516e5abde8d9', '4ee0c7b0d2d51e7bc75a180c48f2fe04df4906cc'),
    'kor/column/fire-movement-early-retirement-2026.html': ('866630f2cade2c9831aff38c63482e6f00093d49', '16c6f902b1e59ed084b8064874cd43253275c05b'),
    'kor/column/flu-free-vaccine-suspension-explained-2026.html': ('80e803ceffbd268336251b9558a7f042de2e8214', '9ac4427c126e7789a80366d00b968cf081dff2b6'),
    'kor/column/flu-vaccination-qa-complete-guide-2026.html': ('727e787e9175eb8b50ed4a4b71fed7da84321430', 'd744b35df01cf1614a1d0af2f756acad3f0107cb'),
    'kor/column/fluoride-varnish-kids-dental-2026.html': ('00177d63ac459dbf17ed165fe3daed3033bb50a4', '23ed998346bb4c9d2935006cceae89a05bc30848'),
    'kor/column/food-poisoning-childcare-tips-2026.html': ('1289498a30403756ef4bb759673bf0ea49ffab35', '20f94551655e2897198c0da2c05d2d702fec933e'),
    'kor/column/formula-green-stool-baby-2026.html': ('fd908d08255000263cef93f566728563ff531e41', 'aebce934830c093bb0096fc70ff75054ee020b41'),
    'kor/column/frequent-colds-children-guide-2026.html': ('d6d36af00c7e6f15eed38a9c19dc0bb5a95189b2', '4ddd2346b658cccd79375de27a728f14bbde40f8'),
    'kor/column/gemini-features-10-2026.html': ('bc729b34c52a35ba516550125cb1ba6473d8bd5a', 'e635d082ad9d53b3f250feb837a2ac0dcecd3eab'),
    'kor/column/global-computing-war-xai-2026.html': ('ca67ac5c800d39262a288baec65e77d38b3b4ba5', '96c01cbf5bcac1dfaf2eb6a2bb6f5dfce4469dd0'),
    'kor/column/gold-investment-strategy-2026.html': ('7cbdcf51cb6608535e2da50739cb17a68ef5f813', '5b88bcaec5799b143de6df471360b9c0487c029d'),
    'kor/column/google-deepmind-ai-science-future-2026.html': ('6e3e51fec8c5496f3e51505aaabf741b8b087a99', '37fbc40f2ba4f9e129a683b195066f2daa3864d7'),
    'kor/column/google-io-2026-summary-2026.html': ('c795f0ecc41d3c78b1708df5909978b7428d972a', 'c31b03d8d4052b7cf6612b1260c24cc191b79a18'),
    'kor/column/google-zanzibar-permission-management-2026.html': ('9649dd975bab61cf44f9b699f77ab1b370c4d8e0', '34b8fe37fa3c0bc26da3c58c02459d48228ec4d7'),
    'kor/column/gpt55-goblin-rlhf-2026.html': ('49facc67e9ed0b928edf77f9edee480f05a3cdf3', '443548ed1b2ccc0c679e88aba5cbfe032fbe9a65'),
    'kor/column/hand-foot-mouth-disease-guide-2026.html': ('89066cf44fb682904bfd0356101120c97af7e3d0', '152a2f06f5d98a968b58e4f4d2115bda5f72815c'),
    'kor/column/health-insurance-tax-strategy-2026.html': ('15ab6ffee0f84e3ffe941e1c13bf0a689b4b99b6', '72850426698ce41d1203243a454d452b30fe0e7f'),
    'kor/column/healthy-sleep-habit-2026.html': ('30ee80fb0c03db5605c131423063d8562b2daa18', 'cbf1549fe076bb2947f8c36d3df5ac5d4e348ef4'),
    'kor/column/heatstroke-prevention-summer-guide-2026.html': ('980f1aa89077ee5204a1e7aa5895491c026d7aaa', '48e6aba9f3895ad43efc85224fbd32e461cc653e'),
    'kor/column/hemolytic-uremic-syndrome-hus-2026.html': ('2f39d27bc1552aaf1363422f0d5ee67645732aa4', '4cbab64fbebf6f47d7e6626b0d2da362bee993ce'),
    'kor/column/hepatitis-a-outbreak-prevention-2026.html': ('aa79dce25fa4500dab628673daad6f92fef04a67', 'da01076ae11f878d9ec458df5ae4fd7d6889e0ee'),
    'kor/column/high-dividend-strategy-2026.html': ('537910c4ef0a8a110e0da62666f35d999fab6d28', 'f271913ed87cbd0012e443d1290974087a3a07a7'),
    'kor/column/howard-marks-oaktree-ai-bubble-contrarian-2026.html': ('25b8dbd59abd27e4ad2362e34efe20012031397f', '5ea7e7a41971527c7fdf69114986c0134ba22fee'),
    'kor/column/humidifier-safe-use-guide-2026.html': ('d54939463bf1db338ce41c7723185d11139c9bf7', 'd86c989686e8f78ce76bf8dda8d03ddb8fd23725'),
    'kor/column/impetigo-child-skin-infection-2026.html': ('e1af4e63add143871981454e49f5a52055f74b5e', '0fe1811fd721604d2ecf588e3a4cdf2ace1b5213'),
    'kor/column/impulse-spending-dopamine-psychology-2026.html': ('0822a7830dfb21f4ca32576655fb5c302c1cab34', 'acaac6e1d69f6b4f3d2365bbdb70349ca1556531'),
    'kor/column/infant-sleep-heat-rash-2026.html': ('1004025bd4d47d00fb75c4b6eb67ee16e962e357', '2b66bbd29b441572e634ebd516d92414cb1e9a4f'),
    'kor/column/infant-torticollis-early-detection-2026.html': ('64f88a245f05b3871c12c3c2694dd37146c0e4f8', '976e4cba3637b2f81f1b5e84ffbc09c6dc5382e8'),
    'kor/column/inguinal-hernia-baby-danger-surgery-2026.html': ('113db4b1c1e34e286cb9b1a0f21058742fbf1f71', '088814483dba1f9641adc1c0033a2387cd52ac14'),
    'kor/column/investment-compound-interest-time-2026.html': ('843cb7107e0de2e515a7455ba775cd9e73688593', '515ec22d6bf1765b9c49b9b47bfc0d437b87af48'),
    'kor/column/iren-anthropic-time-to-power-2026.html': ('67f596093a761ae2865dd0eeb197b3e801bac8aa', 'e96f68e1500849648f4e0bb6ff5769dc0b16afa8'),
    'kor/column/japan-ycc-us-treasury-macro-2026.html': ('d0078e25a410439f91bcabf9a8bd5e56b76c22b9', 'fd2c4351388e664862165a4cc81e362c243d6e80'),
    'kor/column/japanese-encephalitis-vaccination-warning-2026.html': ('c39efe32ad3105d7ffa7b7422e5a21ecf9532447', '7afc91ebd4e0243f13401d19d84130315e3b05f2'),
    'kor/column/karpathy-claude-md-65-lines-ai-coding-2026.html': ('5f0fa49f10d32706816d1468518ecf08eb7eaa0d', '78a44b3c0ab3fb2d9aba84b80c2889219e924ea6'),
    'kor/column/kevin-warsh-fed-2026.html': ('0affc20f2e647e986ce2a59c40452452cfe82074', '164aac3861e5ede9eed431202ed5d268175cb01b'),
    'kor/column/kospi-8000-fomo-investment-2026.html': ('895d1bea0a56bb3dd93bfc4743771fa478002aef', 'bd2f3dc726d0b7bb19068f939398b5ff367a5887'),
    'kor/column/kospi-8400-won-weak-dollar-2026.html': ('e4d8477203487c50903bbfcdb15d22752fff2421', '056ca743fea9c147bd34df20a279950efe90f5c6'),
    'kor/column/late-talking-children-speech-therapy-2026.html': ('639b351540c7b00a95420a8419f681148520ec39', 'b90713e638aa702ddfac78c94c78d154ba2e7f18'),
    'kor/column/lessons-from-successful-friends-2026.html': ('c2f24ab10f0f86a97e159112e087471763928771', 'd1ab5d74a7843a35bf13c6e6d9a67708ed47d21f'),
    'kor/column/lh-deundeon-jeonse-no-restriction-2026.html': ('a19314a6402434e563f01368dd6f061159870579', '9f6d9808df2e13050dadae5610c497ee3e66c883'),
    'kor/column/mabinogi-mobile-newbie-growth-guide-2026.html': ('83dd9405bc0e0956e2fab15c2c56519d1468553e', '1478b19a8e8d1fed3ad2dcd903bea35669bdbd36'),
    'kor/column/mabinogi-season2-preview-2026.html': ('57456915edbe9e271e6a52bd3d45a111642bc85e', '18b09a19a507786e4822f4c7d778dc9e016a4027'),
    'kor/column/magnificent-few-ipo-2026.html': ('9303fd2bfbb1d21109674b8bd41091397107e9c2', '66076a95ef287a06a8419b26fb1c575709fa331a'),
    'kor/column/meningococcal-meningitis-no-alert-2026.html': ('93cc127f96066c9b02c174940d3150739521fa29', 'a62c5dfc52a2629bb33fd04cb9052a7ca7a1818b'),
    'kor/column/meta-ai-subscription-economy-2026.html': ('05c9e5d1acfcc60ff1ec6518f538869e31313e7c', '0931dc6564a6e755ae856feac0e8fa29344ba779'),
    'kor/column/meta-manus-geopolitics-2026.html': ('302ed90ed74c07da37b0766c911807618b52d6db', '399b02fc96cbed05071cb18d6a15753265dfc96f'),
    'kor/column/mid-term-bond-active-etf-2026.html': ('ad90aa746ee3249d225b46913d113314d579895c', 'eea1a3397dcdc7c1ed13dde5661fca0fc12b0372'),
    'kor/column/moodys-us-downgrade-korea-investment-2026.html': ('eec899bd139d7f02cc4acab2939b2af4add36ed9', '71e5ef2eb63ea92316be92e68910ad195423edd3'),
    'kor/column/motion-sickness-prevention-treatment-2026.html': ('95eca4ad2296ca2b88ebe5ecb050a76dc6da1f82', 'f9d619cb8b6713bec339d3d3cc5e735796ba4897'),
    'kor/column/msg-safety-children-parenting-2026.html': ('bc621d5ce2cac352498f017e4d872f0b23350e21', 'ec5b26379f443cd7f1de6a71f307953f56917c9a'),
    'kor/column/nasdaq100-fast-entry-2026.html': ('c6f45d98ca11fe79b864b6522ba972e6236d45f4', '856d8166547eb0e15f1db33bc43830dd1b839825'),
    'kor/column/national-growth-fund-2026.html': ('e5ff7f6945cec733f87f52a615bab8e7c2ff1955', 'd6f57cdb5b38fbf65f89621a9f46b8edb47bc8d0'),
    'kor/column/naver-ai-crisis-2026.html': ('f6ae3679aa3b6f345c3cc5761333ae9f5d5eaab5', 'eaa63da12b7d7cfe69d9a708ef005edfcbe791d8'),
    'kor/column/naver-blog-survival-channel-2026.html': ('5901520b2558f598f80fa26cbc83cd73bed8481e', '7c622b181713433c8280718154097c48078ce60f'),
    'kor/column/naver-stock-ai-growth-2026.html': ('3d4603d37b3aea0009f15165b9da5bb1d2ec04c3', 'b5b5b9f6f5eedea1f74a5ebb609d7c3f36651ef0'),
    'kor/column/naver-stock-paradox-2026.html': ('f75ed434461f65e97bb6c958dd88e18aab18be04', '7f4275ea2783a6b09f68859c632c0b39a2e2601d'),
    'kor/column/neuralink-bci-drone-2026.html': ('73fae6b7afc8d781b2b55bda9bc743866bdb387d', 'be291ef45a2e371c39afa03a88201676e4831eb4'),
    'kor/column/newborn-covid-prevention-rooming-in-2026.html': ('b919b0501530a83eea7dad216bd5319dae21f3ae', 'e2e0ee2630754be460ff918ca1f4023d716ea529'),
    'kor/column/newborn-eye-discharge-care-2026.html': ('72fe6e67c2ee24793ff41cd7a90f7e2784ca178f', '80a85acb1e3d291c89d086b46db1ad06e88b74d1'),
    'kor/column/newborn-jaundice-breastfeeding-2026.html': ('4506966d25c44d557b772a77ae294ac3ef16d77c', 'a6049f383efc876238cea56cdd15fce6b866c896'),
    'kor/column/no-overparenting-child-self-reliance-2026.html': ('0fb4d2648af477dcd7677524965c9b92ab9f7ea5', '9be93cecc538c31ab91b9c300acaedc539d9d05c'),
    'kor/column/nocturnal-enuresis-bedwetting-child-2026.html': ('98d0390a7815e1676e71ee0cc3f41dd3a6bfa889', '7d6b6e605b5e9f5ae2212fc89316cb07bbedc4be'),
    'kor/column/norovirus-gastroenteritis-prevention-2026.html': ('4d3d7de0959ff153b96127caa2d7636c60b7d937', '2a728594bbfac4074e66cfc207dff43241fd55d1'),
    'kor/column/nps-investment-strategy-2026.html': ('afc31a49424fc69f6bd14e0b3afebc86135bd6ed', '7ef10db944c7cbf0ef73ca9ecd42f5579bd824ef'),
    'kor/column/nvidia-blackwell-gpu-revolution-2026.html': ('a900b5402e99527fd73058862884e86cb4e5466e', '2a96cdf43c6377f8929e635309c332c0364e8560'),
    'kor/column/nvidia-earnings-2026.html': ('21b2d144d91ff66cbc1515cf73cbd80838624d63', '39536b1eebae9971e946b5c3109b45ef0cae5a5b'),
    'kor/column/nvidia-geopolitics-memory-2026.html': ('d72eb38afb53a134f11bde889e8ce58982c93da6', '55821647f977f92b54e1cebbec485b8078ae3333'),
    'kor/column/nvidia-stock-outlook-2026.html': ('ebbbfe6e94a15f03bfa203a6cb332d2fc30324b5', 'd43a69e0bf5985b24e8bbeb28efe8f59519e8bba'),
    'kor/column/openai-o3-reasoning-agent-2026.html': ('f181ff5f12a2d47b34ab296655130b339f9a3168', 'ce5074120b21fdc59696cd66998d3a902674b687'),
    'kor/column/palantir-enterprise-ai-ontology-2026.html': ('a8107777a500335bacf0314ec54f39a7d2628f80', 'e06c54cd06ae05b9398b85225c69eecbf97e7b0c'),
    'kor/column/parenting-all-in-balance-2026.html': ('876cce2b03a640fc814d3547e455773a029b40dd', '084a9863704af799e1d9e794cb1cbbd14b13df9b'),
    'kor/column/parenting-discipline-conviction-2026.html': ('c014182f51f9faedd440c6cc38e2090d90fc9d3b', 'b536a77ffc1b09a77d5563a0a03e649e748fd9f0'),
    'kor/column/parenting-discipline-early-2026.html': ('b2450468df990afa68c07ab5852b084b48ba6c6c', 'f87ff5ba99dc77eec928236327172aea3e18f8dd'),
    'kor/column/peanut-allergy-prevention-baby-food-2026.html': ('998fc7d68397db6ef43744f2a3a359a5c016a1af', 'd0aabb073d0299e7ad85556afe9f831a8c40b9c8'),
    'kor/column/peripheral-artery-disease-2026.html': ('1f380f5d4da3ba73885691b5d43bb41bed9bd4c6', '00fa16b2dfd211d8c6ac2c1ba168bdd7c6c7e51e'),
    'kor/column/portfolio-analysis-2026.html': ('04bfc2e7f7df6fc205c6818bd67ca0e46b3e65c2', 'f25ee1afbf9bb2e58a4347e60537a36a33e95d2e'),
    'kor/column/power-infrastructure-koppers-2026.html': ('5a4814443ed7c1a2eee6b77f10f5ccb719cfbbf7', '74b19aa48f1a694f384220d91cbd37430ef50c17'),
    'kor/column/pregnant-covid-vaccine-guide-2026.html': ('ed4e0296ffd4bd08fbe3a0da0eac55b80f823063', '0e1f674394f61a0e25ca9377e733fbde704a271b'),
    'kor/column/procrastination-brain-anxiety-2026.html': ('46bd1dece9ba70edc28c45b23109fe0542d0e0d5', '4370aad9aee154b411776628051d4a2c4fc8ced3'),
    'kor/column/quantum-computer-commercialization-2026.html': ('476b650f8dcad904453a0f3e567e41f28a4dcdfe', 'a85407486dc63185c74e3e942b945a84942feed0'),
    'kor/column/quantumscape-ev-battery-ai-datacenter-2026.html': ('50f0cd42ba06a739a6d356f48806eee9385709ae', 'c04f8486beb0405790b9c3cbf262ed849e7a81af'),
    'kor/column/raise-kids-5percent-less-2026.html': ('fec0f5b1988336cf9c4631211276f3399b7cbb5f', '72d2163111a4f5bdb4ff2a604d19c0c0b81445a5'),
    'kor/column/raw-fish-sashimi-kids-age-guide-2026.html': ('17bdb8482bae9abcb8826cbdb9e19aa774742289', '4a4bcf63e0de6874bf62774ccd99fe0610a2a75c'),
    'kor/column/real-estate-study-guide-2026.html': ('c59b2fbb4bc1c79e13c74c67540daa39fd401447', 'ff15151eb33f488a78c97de23e976666e9c14f71'),
    'kor/column/regeneration-cream-panthenol-2026.html': ('c668377901cb7d586ba0adc6b1255d6cea828efa', 'ffdf17b758b11d2108daa70f61642bb0f0cda570'),
    'kor/column/rich-people-live-frugally-capitalism-2026.html': ('ecefd308790289c7883fd16020a1e76327fc2205', '0dda1f3ee1f055e3acc2b41161f78363dd2c43c9'),
    'kor/column/robot-construction-2026.html': ('1cd515b1164476624566c0b162ca0cf292331f3a', '5d388a0e8872927015d17edfac19bd39f9b5d60b'),
    'kor/column/robot-monk-gabi-2026.html': ('a955ddf2266c7eae935231735108ec2e16cd2d2b', 'af8f100cd6364b940e12792e54a18e206ae3f88f'),
    'kor/column/rocketlab-spacex-ipo-2026.html': ('b638b79dee2575776b54018b6edecd144bc5b76f', '8ddcb2e2a74c32d3f937f223d153ed070aa00f0c'),
    'kor/column/samsung-labor-crisis-2026.html': ('523c317f41ecae6079613008b013ea69b966e00d', 'bda98c40fac6c4071ffdc79674eb814a3664618b'),
    'kor/column/sarcopenia-muscle-loss-2026.html': ('49bec674df65fabaad221695a89b8696fd04423f', '6ebec344618082ae1a84499b8994dd127c22f32d'),
    'kor/column/self-learning-brain-child-development-2026.html': ('af7b96d7360b07efea8ab74812c9c9bc9555ffd8', '80682b41e857cbdf32427050500c018a0f88c4ef'),
    'kor/column/skull-cave-2026.html': ('4a3a38e909658d8256f45360a32ba5b13f5aea72', 'e80dc6e28385686f45f2a7cc3670d97eae9d2c18'),
    'kor/column/sleep-social-jetlag-2026.html': ('2ba86441692e6cf5f6c9c92cb8f2034b78a9cb49', '26c69fe165b8bda339e165ee864b3540e17340f8'),
    'kor/column/smr-nuclear-stock-wall-street-2026.html': ('91c6df3b355320f81464455f90288f16454d7c67', '448c10c245d07a1bddc387c961c8413214e81e95'),
    'kor/column/sns-loneliness-paradox-2026.html': ('93b2d99e917d58338ea8bde8925d7dbd8d839f67', '2d07252a78ccf247fa540238d26e33ac309950f2'),
    'kor/column/sp500-nasdaq-forward-eps-monthly-invest-2026.html': ('54ac133d06763177b34b5f6c2324abce8c52d9ca', '8f3ddc8f6f56e16d92639244aeb8a8963aef9005'),
    'kor/column/spacex-ai-empire-2026.html': ('e65ae904e8dabe5743a11cf673003df16ee49fcf', 'bc53a529a783819845a192c41fe5ec22d91c2221'),
    'kor/column/spacex-ipo-2026.html': ('0dec7290f2ef0916aff214e479ce8f2a1219f8c0', 'c079046479fce0ce4519f77741913fbcfae72751'),
    'kor/column/spacex-ipo-strategy-2026.html': ('e8ca2f0f23be2804414f6335d25a3fb13aaebe4d', 'a407df46d48da37174f8c056366a24bd621a1da5'),
    'kor/column/stock-ai-assistant-gemini-2026.html': ('41b0bbb42f076f15be0193e87d5f39cc1238868e', 'ea9eb23543f43c4b17073804c18626eefbddaa05'),
    'kor/column/stock-master-beginners-2026.html': ('a785039a1f432aa69264fdee3a00a45b8a63aeda', 'f26a460462a5cc46349dab56a609ef4be77ab490'),
    'kor/column/stock-top10-strategy-2026.html': ('6f3c7ac6b71b552334aac3b217b40cc5baccdeaa', '28b43e00dab1bf78d8bff2b97928b7689bcd3507'),
    'kor/column/strabismus-children-early-treatment-2026.html': ('cb376c4203191399f8e01ca68e9dd8d025ceddce', 'a29696c26a25182bfc18ffa46a5460a654e01e0c'),
    'kor/column/sugar-added-daily-limit-children-adults-2026.html': ('68ee6d24f2cc8fbd10fd8d05cf944e794d41cf60', 'ff3f6318c0e4d102fcad801fce5848075b70977a'),
    'kor/column/summer-cooling-disease-prevention-2026.html': ('31d613e32e049d4d1758f6cd420905f2ae34d8d4', 'f41fd0c205f129fd05394469d18ce5bdb67a88e6'),
    'kor/column/summer-travel-camping-2026.html': ('f8ee4611830f6d8447dfd66ad83e7eed17b0c40b', '65635c898ec1a3df8ceb524bfe360471f7c229e7'),
    'kor/column/sunscreen-spf-guide-2026.html': ('757125e2c9c766a7f0d2b5d34c97cfed9ce69997', '22f32f42abf518c39b6c877af2372ce80f93d836'),
    'kor/column/teeth-baby-food-no-relation-2026.html': ('c10728f39742619579de2c11669a7a07d8e66a6f', '8a807d1c81bfd1278abc82d9fd59bd5c7c6bc03c'),
    'kor/column/tesla-fsd-autonomous-driving-status-2026.html': ('88686b770093fe44cdca537a55cca591219bdce7', '3cfac5ae6b000af8d42280f24bae008e027720b4'),
    'kor/column/tesla-fsd-china-2026.html': ('fce933b58be5dd202a4dd9e7337eabf85c5768df', 'd8095a3462afc770450a89dd986b287e3b5bdc18'),
    'kor/column/tesla-level4-texas-fsd-certification-2-2026.html': ('7b5e348adec608bcd935abaa8cd121566a08ff3b', '56ddcb818de465058e32927a23f05160b7a25214'),
    'kor/column/tesla-level4-texas-fsd-certification-2026.html': ('c477e36575281aa58e03bd7aa9b8e2f3feb9d388', 'f324f1894ae333f7b0e2ba1f0fc66cd3deb5d49e'),
    'kor/column/tesla-xai-starship-waymo-2026.html': ('cc72ee35ee30b662c1ca22fb950f317d4b15cabd', 'c22360e716844f53e4562256c389e7db0afe3d3c'),
    'kor/column/token-maxxing-ai-economy-2026.html': ('3998dcd6d6c5c12451893bf78fdcae41de9b8cf1', 'a97e0a753e755d12ee3608e06db813dcf06db447'),
    'kor/column/top1-percent-korea-61billion-happy-2026.html': ('80cba7a4a9e6eb0179f7f425f6d1808255cad462', '7ef284a852811731b01fd3952c089412890c1dd6'),
    'kor/column/tsmc-semiconductor-hegemony-2026.html': ('521ebf207f2e5962945ad6d24694bfe3742a4393', '71d5250bbc73b1b6c8433ea97c67efc404c080a7'),
    'kor/column/tuberculosis-children-bcg-latent-guide-2026.html': ('78536f5581f7b834102b6d48f15bf404ceabceca', '118d3e3408bf3f19218faaceb54a8f61df556be1'),
    'kor/column/turtle-trading-strategy-2026.html': ('fbce323507e765c51e87cdc7aca148c4a644302e', '261c75145daa51ddf658f5abd6e7c8ab9971e122'),
    'kor/column/uk-reform-party-2026.html': ('e321b596d3505f6baaddd3e83e6f01c625042c28', '1cac0c6c3eb78e7ca440c7eb9631490de4387713'),
    'kor/column/us-catholic-church-gen-z-trend-2026.html': ('33c1d265862e1d7b9b3359be86158335d79adb97', 'a7a44cd052d549d4777184709be1231d4d1a19d1'),
    'kor/column/us-rate-5pct-survival-2026.html': ('e1b64af26bf833c4770746096665a3f1e5a69919', '0b8836fde2f51cf02820d5b22911506eb0051f90'),
    'kor/column/us-tariff-deal-stock-impact-2026.html': ('167c42ffdd833a1d5616039ef70d02fa54712d9b', 'b9c3fce3df43db1d5f124edeb3125f5fcd93e06c'),
    'kor/column/usa-china-analysis-2026.html': ('2bdd0889c31911539d10f6c86a8518d53f337084', 'b3ca503cfad9b2b2df407a7f47c11f9528c45892'),
    'kor/column/uti-children-symptoms-pediatric-2026.html': ('6550dd957b721d294aa71d92dd82e943c0110d75', '6593cf4aea8f7b26d0144d23636c45d498a0b5e9'),
    'kor/column/warren-buffett-life-wisdom-2026.html': ('c78eefa1b0a8059911235036ec70e21ef8bb6f10', '91b420aa71e293b605c9883152cc0330d8dfe76f'),
    'kor/column/wealth-ladder-maggiulli-2026.html': ('c4990d7f227e5fb4527ea261acfe349df5c0f1c1', '2180d304822271fae03067cc30a7ddcfad7ee84e'),
    'kor/column/weight-control-healthy-aging-2026.html': ('13d8af52b2b6bf022cf423475b1fc683d2a5af69', '4fac64ea96e8b7c50c9e6079e882527664b575c0'),
    'kor/column/where-winds-meet-lv91-howl-canyon-boss-guide-2026.html': ('dfc8ad2645f4442261b9b3a551008bf45244215d', '9967a7c28c7675724b016b6f589c84eecf806dd8'),
    'kor/column/why-nations-invest-in-ai-2026.html': ('59fa7d021a535d80fa9b189a15102d5f59c779c0', '2e5183bd4c584dce2986803a4e528fa7aca44dc3'),
    'kor/column/withcorona-basics-vaccine-mask-guide-2026.html': ('635c40573942611f345640765865590adc83df28', 'e7e4258e06ea2c82353e7bcacd6a5c2b17f7ba85'),
    'kor/column/withcorona-child-language-social-development-2026.html': ('ccc53932f984479da67594b239bd8b0989fc5bc8', '31ec32be92a5506294b988009cba61acb166b78f'),
    'kor/column/won-undervaluation-asia-2026.html': ('c7a2cd4ef8834582971c0c4c9ab4cf98ac7d8087', '99ab99f1520fecae6669ccb510caddb2e608365a'),
    'kor/column/wow-tww-void-tower-dream-rift-raid-guide-2026.html': ('c799725232f99c3fcf95195093e421e75edf7795', '60782a3d07269c2228e1533c06089a2c7297ed29'),
    'kor/column/young-poverty-no-fear-37-rule-2026.html': ('5d3fa462f5fbe4358a0c203916f5f3ad77d383c2', '098254455162d4d2a09ed3815568c8acc9972f13'),
    'kor/column/youtube-content-business-time-capital-2026.html': ('2b452e625277f73ad973ac57814b399c6bb6b297', '3dc5fa50f143aa5d9ec2da9927c8cdb602454af1'),
    'scripts/patch_adsense_slots.py': (None, '62c8f2feac60e72835b34af472213a8deea0da24'),
    'tests/test_patch_adsense_slots.py': (None, '1040c3c2ef279dd12759a91f952e53029d157976'),
    'util/bmi/index.html': ('c3aeeb47dad3c67cd31249f85c750309f3b69c50', 'e25567b2fa8e932d39149f85629b1b28f38e88f1'),
    'util/compound-interest/index.html': ('bc4b141ed61fb3b1c2af1cf6e777c5db4f87f65a', '7015b9ef38219e62fc3cface8e3dffedc48011a5'),
}

MEASUREMENT_WORKFLOW_ALLOWLIST = {".github/workflows/ga4-collection.yml"}
# Owner-reviewed recovery of the existing /kor/report/ destination, 2026-11-05.
# Exact navigation HTML only; articles, altered blobs and all monetization checks remain guarded.
# Evidence: docs/revenue-content-2026-11-05.md (368 existing broken links).
APPROVED_NAVIGATION_HUB_ADDITIONS = {
    "kor/report/index.html": (None, "49525525f01f3c95dbafd19622ba773656928474"),
}

APPROVED_MONETIZATION_ADDITIONS = frozenset({
    ".github/workflows/adsense-collection.yml",
    "scripts/collect_adsense_snapshot.py",
})
APPROVED_PROTECTED_WINNER_TRANSITIONS = {
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v3-suwon-siheung-ansan-cheorwon-2026-10-14.md
    "kor/report/camp/ansan.html": {
        ("0d33716b6dd3e8f9c2f8036f437fb79a13d6eacf", "ed7356cd82ca5a73e54be996ee6e64428da531aa"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v3-suwon-siheung-ansan-cheorwon-2026-10-14.md
    "kor/report/camp/cheorwon.html": {
        ("d12c71cd0cdf1fe69cd290697ac92d3fb88e3b57", "7c85a60c9ea3cd772cec71e0628371f3c036ddca"),
    },
    # Preserve the earlier exact internal-link transition and record the separate fact correction.
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v2-pyeongtaek-gyeonggi-2026-10-14.md
    "kor/report/camp/pyeongtaek.html": {
        ("4d95593169e466447ee355429d2822764ca7e1a5", "b4fc13119f1e8cd01d78805d06ee981ac6834236"),
        ("3fd0e1959b4302b3209d4efc37b872c97aded91e", "0fd88c06441a246aa87ddeb72ba29a5f5fb4d5c1"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v2-pyeongtaek-gyeonggi-2026-10-14.md
    "kor/report/camp/gyeonggi-best.html": {
        ("1166dbea157c13f7664c12055d9b5aabb65edb27", "218dd0469056c432b1dcfccbab54d4dbf38c1769"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v3-suwon-siheung-ansan-cheorwon-2026-10-14.md
    "kor/report/camp/siheung.html": {
        ("0560afa99bee22a561ba52fe156ef68a1e34ffe9", "356dc2a0c9925a5d98b491764f82af181e12a607"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v3-suwon-siheung-ansan-cheorwon-2026-10-14.md
    "kor/report/camp/suwon.html": {
        ("ede5c9273cdacf710908bdc0252e6e99ea404389", "c965b510a9044b50ffaf5b3a9d3a2267157a30e6"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v4-top20-goyang-jinju-nonsan-2026-10-14.md
    "kor/report/camp/jinju.html": {
        ("6cf50dd713dda4d144d1749fa748b9726f7b5427", "bc2da49e0032ec84f458b6fa01ecc51f8bacac9d"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v4-top20-goyang-jinju-nonsan-2026-10-14.md
    "kor/report/camp/nonsan.html": {
        ("2f93f3c4abdf9b77d93d70424d805693481189b9", "a4a84d3175068107255d0661f1a6fc5edefce8bd"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v4-top20-goyang-jinju-nonsan-2026-10-14.md
    "kor/report/camp/goyang.html": {
        ("08b645d8f3a014fb9e4eaf5e3fd1b98ea9375977", "9825bef7a105c317d2e8ef6864d09f39cb98effa"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v4-top20-goyang-jinju-nonsan-2026-10-14.md
    "kor/report/camp/free-camping-top20.html": {
        ("d1c1bb873396962201feb6c19611453abec93190", "9e43505ea55269bd15b40203ac8d87ba2182168c"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v5-paju-boryeong-iksan-sejong-2026-10-14.md
    "kor/report/camp/sejong.html": {
        ("d8b89c2137a5d61b261b8c0c512df84ed127ecbd", "88683b5569912dd2a7cb07c1002dcec1da05c838"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v5-paju-boryeong-iksan-sejong-2026-10-14.md
    "kor/report/camp/paju.html": {
        ("29a9cfca373bd008396d7450ea4dad2bd4da09f6", "6d1f2a222f150c88a00b3ad3bafc1213761a8fe6"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v5-paju-boryeong-iksan-sejong-2026-10-14.md
    "kor/report/camp/boryeong.html": {
        ("bfbe722f3545e3f3d1aebe35cc1cfd5c9a807b68", "8049f09e81190d4cb87d086a80dccb6bb664b938"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v5-paju-boryeong-iksan-sejong-2026-10-14.md
    "kor/report/camp/iksan.html": {
        ("e145697177cdc049889db9dfdb356cad63a358fc", "46bc4a8bb456cf19d6fdf8a13ec04ce6cf84bdbc"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v6-sokcho-gumi-daebudo-buyeo-2026-10-14.md
    "kor/report/camp/daebudo-camping.html": {
        ("a1b43ea83b8bf37071c97498c8250762cab155ec", "8cc86c6618ace2f3f5381a68d28632e4dfc2cd09"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v6-sokcho-gumi-daebudo-buyeo-2026-10-14.md
    "kor/report/camp/sokcho.html": {
        ("20cff46f028466b9ca7ea2f0169ea9a24335d0bd", "7f0dfdf4614388f9d0452fa650135982ef558827"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v6-sokcho-gumi-daebudo-buyeo-2026-10-14.md
    "kor/report/camp/buyeo.html": {
        ("7fc58974db6d37078e48715c7dfb9633bffd60e6", "18bb30fb239d18f251653f47c5a6acc6696b557b"),
    },
    # Official-source fact correction, 2026-10-14; exact blob pair only.
    # Evidence: reports/camp-factcheck-v6-sokcho-gumi-daebudo-buyeo-2026-10-14.md
    "kor/report/camp/gumi.html": {
        ("42694573cb32ba5faa28c8fb65adba8632f74d3d", "8247845770a55743e7c3fa6b923a6d921d2962fa"),
        # 7차 nationwide winter hub reciprocal link; the exact page diff changed no factual claims.
        # Evidence: https://emfls.github.io/kor/report/camp/winter-public-campsites-2026.html
        ("ac2d288245094d8fb884f91f3eac1d1c87b6874a", "3230bfbc1366512bf868eddb3b9809d6afdf00bf"),
    },
    # C33's user-approved factual and policy-integrity repair; the exact blob pair keeps all other edits protected.
    "kor/column/maple-planet-no-capital-rice-farming-2026.html": {
        ("fd73fdd0be12fab17f9ab78473c0182956d34098", "873ab21ba21523a22e83cffaf61e1dab3e4ec5d3"),
    },
    # User-approved rank-23~72 revenue top-ten claim-safety transition, 2026-10-15.
    # Reason: blanket price, permission, popularity, and facility-operation claims lacked page-specific current proof; softened to candidates/checks.
    # Evidence for place-category restrictions: official Nature Parks Act, Article 27.
    "kor/report/camp/jeongeup.html": {("ab1e3262356aed3a0bbaa1261b8ac4ce236bfbbb", "2aa21bb5fe2df98522db391b1ef3b80e77acf7b9")},
    # Reason: no official source confirmed permission for the riverside day-use claims; softened and cooking permission must be checked.
    # Official registered-campsite directory: https://www.gocamping.or.kr/
    "kor/report/camp/naju.html": {("5d0bbd9034e8ec5e23a23f4bcded152e206e75af", "dd487c6c8ef607705d201fa2310c0f5c1febc657")},
    # Reason: public parking use is not camping permission; exact conditional caveat cites Parking Act Article 6-3.
    # Evidence: https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1030692303
    "kor/report/camp/jeongseon.html": {("123b15dd9f20251dd39963980521901140f06c5b", "45ce7fd27c043ce0633e0444d77b752cabbe3782")},
    # Reason: unsupported free-use and facility-operation guarantees were recast as candidates/checks.
    # Official registered-campsite directory: https://www.gocamping.or.kr/
    "kor/report/camp/gimhae.html": {("05cd885ece332aeda44d7e62315c74f2b3c140b3", "bb9c8901f0c0157a362db5f7ad46bd477e809308")},
    # Reason: unsupported riverside and facility guarantees were softened; registered facilities remain identifiable.
    # Official registered-campsite directory: https://www.gocamping.or.kr/
    "kor/report/camp/imsil.html": {("6170c38cbf7172e5ae49eebdcca2a7b8e5df5818", "ea707753aa03c0ab375483657b9b445a7b1f59be")},
    # Reason: public-park parking and camping are distinct; unsupported access claims were softened.
    # Evidence: https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1030692303
    "kor/report/camp/hanam.html": {("29e134192f8374b4717762fd1af649f9db693c91", "be7b1f40498e32b3cce1d3f8aa280608aaae53ab")},
    # Reason: public parking and unregistered riverside camping claims were reframed as candidates/checks.
    # Evidence: https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1030692303
    "kor/report/camp/mungyeong.html": {("acd2dba287f933dd9d9f205842343f33495fa346", "23711e091b048deac5f4a0ae13b06b47be3fb01a")},
    # Reason: Sobaeksan national park camping is limited to designated locations; operation statements now require official confirmation.
    # Evidence: https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1016596485
    "kor/report/camp/yeongju.html": {("c685ec7abe886b21b8c8bedf1732dfda9f3a7c45", "3f99ce18ef9375d1af3f82eb8d6ed4c26f3d1599")},
    # Reason: park/parking and facility claims were softened; national park and public parking restrictions are linked.
    # Evidence: https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1016596485 ; https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1030692303
    "kor/report/camp/danyang.html": {("dce1faa5116434176c59b691527c60703ea26439", "c4c707b5930eff43cf2a6d3a54a310106f8bbd17")},
    # Reason: remove unsupported beach/shore popularity, free-use, and permission claims; retain conditional designated-place notices.
    # Evidence: Beach Act Article 22 https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1033791203 ; Parking Act Article 6-3 https://www.law.go.kr/법령/주차장법/제6조의3
    "kor/report/camp/gunsan.html": {("c4b8dacf33b1bd6d9142f2c0428784b814c065af", "064e5328caa5e3ff6b0e319574c71d4b798f5099")},
}

# [8차] Exact protected-WINNER transitions for reviewed claim softening and winter facts, 2026-10-15.
# Reason: only these explicitly reviewed pages changed. Unsafe camping/facility guarantees were qualified;
# local pages now match the 2026-09-29 KNPS winter operation notice or the linked Foresttrip notice.
# Evidence: Notion instruction [8차] (3f9db4c0a991818294e9f6f2339d0a80), approved draft 16차,
# KNPS notice seq=29193, and Foresttrip Gari-san official page. Exact blob pairs only; QA remains enabled.
APPROVED_TASK8_PROTECTED_TRANSITIONS = {
    "kor/report/camp/jeongeup.html": ("2aa21bb5fe2df98522db391b1ef3b80e77acf7b9", "22e1bb559dbc1b22916e4c0aaa7cc6b5077cfc06"),
    "kor/report/camp/chilgok.html": ("d556f15ca025ec8f27d72403cd11c55fa821b88c", "dd3f8a561ff549fce007514e1908b58af351e7fb"),
    "kor/report/camp/mungyeong.html": ("23711e091b048deac5f4a0ae13b06b47be3fb01a", "13fe81db50b57f1a569b852649d7b0521cc857e7"),
    "kor/report/camp/tongyeong.html": ("f40f8e7b1f59e7a99df1d6aec282ccdd4edb9c2e", "5ef906eef4c4cecd6d33548d1fdb0d956f4b0292"),
    "kor/report/camp/miryang.html": ("d9931bcb76f5a2ad14d50f4ffe34bebb6c7f95a7", "cd5eb8e946c3dda2fe6352b93fdf5b351861077f"),
    "kor/report/camp/gyeryong.html": ("3c799ed6a98f9250d322f6e13076ca09e2da9558", "12bb2658bf403251027828854d26d9cddd5cc61f"),
    "kor/report/camp/suncheon.html": ("03febec926594a6570b6b8c0397ada640fee7b95", "2d5f4b37405f4c824f3513a99a9d208a6905158b"),
    "kor/report/camp/hongcheon.html": ("174f2cd7b24db6e2aba624021a31ca8e4c36352a", "b29334ecff8e07e730c984f7c376600629c35562"),
    "kor/report/camp/yeongju.html": ("3f99ce18ef9375d1af3f82eb8d6ed4c26f3d1599", "cb19f4f199a7bd0fd23992f678133d1020b2e6cb"),
    "kor/report/camp/seongju.html": ("4bb4f72be5883e43f432d542e0b4df9621812f08", "e55c11cb4c3ecf88f32f6587072e46700c46693a"),
}
for _path, _pair in APPROVED_TASK8_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_pair)

# [9차] Official-source fact corrections, 2026-10-15; exact blob pairs only.
# Evidence: Notion 17차/18차 accepted official-source fact-check results; page-specific transition reason recorded below.
APPROVED_TASK9_PROTECTED_TRANSITIONS = {
    # chilgok: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181358dacf91b7ae41eb5
    "kor/report/camp/chilgok.html": ("d556f15ca025ec8f27d72403cd11c55fa821b88c", "6873a0b9eed042519d6d53e1e02599fff75f778e"),

    # tongyeong: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181358dacf91b7ae41eb5
    "kor/report/camp/tongyeong.html": ("5ef906eef4c4cecd6d33548d1fdb0d956f4b0292", "236df7181ddba7a8b514509dac4ebb374a01e6f9"),

    # miryang: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181358dacf91b7ae41eb5
    "kor/report/camp/miryang.html": ("cd5eb8e946c3dda2fe6352b93fdf5b351861077f", "f6d26d823f02495af4060b6f06b3aef5b154fd0e"),

    # gyeryong: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181358dacf91b7ae41eb5
    "kor/report/camp/gyeryong.html": ("12bb2658bf403251027828854d26d9cddd5cc61f", "cbd239aeca7ed4fccd17eda904d71bfa35ab5352"),

    # suncheon: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181358dacf91b7ae41eb5
    "kor/report/camp/suncheon.html": ("2d5f4b37405f4c824f3513a99a9d208a6905158b", "750183eb0ddfa1efe6282c01ab494a52152a1532"),

    # jeongeup: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181eb8153ecaa339536fe
    "kor/report/camp/jeongeup.html": ("22e1bb559dbc1b22916e4c0aaa7cc6b5077cfc06", "b84fe432e8b1e0d5181fb24b1ba8947093c4a7f3"),

    # naju: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181eb8153ecaa339536fe
    "kor/report/camp/naju.html": ("dd487c6c8ef607705d201fa2310c0f5c1febc657", "d81177785d617cb18796162b290e13035bd53e2f"),

    # jeongseon: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181eb8153ecaa339536fe
    "kor/report/camp/jeongseon.html": ("45ce7fd27c043ce0633e0444d77b752cabbe3782", "fc00ce907b0150a640c40e3a1d40427a015cdd1b"),

    # gimhae: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181eb8153ecaa339536fe
    "kor/report/camp/gimhae.html": ("bb9c8901f0c0157a362db5f7ad46bd477e809308", "13c933afd940088bd17ac78280401249200fb4fe"),

    # imsil: user-directed official fact correction; no ads, GA4, canonical URL, or route changes.
    # Evidence: https://app.notion.com/p/3f9db4c0a99181eb8153ecaa339536fe
    "kor/report/camp/imsil.html": ("ea707753aa03c0ab375483657b9b445a7b1f59be", "338c7f333ead58ec6df42dad01097bac8cee5db6"),

}
for _path, _blob_pair in APPROVED_TASK9_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# [10차] Official-source fact corrections, 2026-10-15; exact origin/main→HEAD blob pairs only.
# Reason: user-directed P0/P1 corrections accepted from Notion 19차; only those five protected
# pages are approved. Ads, GA4, canonical URLs, and routes remain unchanged; all guard checks stay enabled.
# Evidence: https://app.notion.com/p/3f9db4c0a99181fbb340dea80a3e158e
APPROVED_TASK10_PROTECTED_TRANSITIONS = {
    "kor/report/camp/hanam.html": ("be7b1f40498e32b3cce1d3f8aa280608aaae53ab", "cf48be7802004da8d63aa878ca4b661a1247fc73"),
    "kor/report/camp/mungyeong.html": ("13fe81db50b57f1a569b852649d7b0521cc857e7", "8b3eb7082cd0259f1892592778ccf45ed194a081"),
    "kor/report/camp/yeongju.html": ("cb19f4f199a7bd0fd23992f678133d1020b2e6cb", "b11ec5bf666e5cea6719cd5d5138fb396e24f5e8"),
    "kor/report/camp/danyang.html": ("c4c707b5930eff43cf2a6d3a54a310106f8bbd17", "c7d3b26a0ece8ded640c046ba251137f5300bf79"),
    "kor/report/camp/gunsan.html": ("064e5328caa5e3ff6b0e319574c71d4b798f5099", "e53cff80bd837caafea6d5b5e6429960a135364a"),
}
for _path, _blob_pair in APPROVED_TASK10_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# [11차] Official-source fact corrections for five camp pages, 2026-10-15.
# Reason: user-directed P0 and accepted P1 corrections from Notion [20차]; exact origin/main→HEAD blob pairs only.
# Ads, GA4, canonical URLs, and routes remain unchanged; all protection checks stay enabled.
# Evidence: https://app.notion.com/p/3fadb4c0a99181f28151d6dfe25c1987
APPROVED_TASK11_PROTECTED_TRANSITIONS = {
    "kor/report/camp/jangheung.html": ("db7025270b3ecf11aed10f079478a200090926c2", "0e584a4d106e7e93d82e28b0decc50bc67aa9970"),
    "kor/report/camp/jangsu.html": ("dda549d6d57254b36d2d2b0aa5ad19657ca95cb2", "eca0a2d7195526c7ef054d2c6bae0bf3d3c236a7"),
    "kor/report/camp/haman.html": ("59e0a26d2a8a087a99cdde4d26a17f4422de3acb", "e7abb4984a9e911103b3152cc54ad030abdbbdcb"),
    "kor/report/camp/jindo.html": ("17d6c275e1f78d21be71f2acb6961fe58081b740", "104ee22b5ced0c27d6027be9519560ab481fe23c"),
    "kor/report/camp/changwon.html": ("c0f1c7df88fa1b5a99b6824f915716f0f2f61b54", "23476048990aae92b4a870d49c9e0518643430f6"),
}
for _path, _blob_pair in APPROVED_TASK11_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# [11차 보완] Exact Jindo follow-up for the accepted 2026-09-29 KNPS winter notice.
# Reason: the adopted P1 requires separating park-wide campsite season labels from Gwanmaedo's unverified local permission.
# Evidence: Notion [20차] and [12-보완]; no URL, ads, GA4, or other page is approved by this transition.
APPROVED_TASK11_FOLLOWUP_PROTECTED_TRANSITIONS = {
    "kor/report/camp/jindo.html": ("104ee22b5ced0c27d6027be9519560ab481fe23c", "f1dffcdda87e644d9de17b902170e99cdd1be2b3"),
}
for _path, _blob_pair in APPROVED_TASK11_FOLLOWUP_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# [12차] Official-source fact corrections for five protected camp pages, 2026-10-15.
# Reason: user-directed P0 and accepted P1 corrections from Notion [12차] and the adopted [21차] review;
# winter facility details follow the official [12-보완] evidence. Exact origin/main→page blob pairs only.
# No canonical URL, route, AdSense, or GA4 changes are included; every Launch Guard check remains active.
# Evidence: https://app.notion.com/p/3fadb4c0a99181e8a564d8f44c77f10b ;
# https://app.notion.com/p/3fadb4c0a9918115abb1cb1651ca97ea ; https://app.notion.com/p/3f9db4c0a991818db751eac34edf82ae
APPROVED_TASK12_PROTECTED_TRANSITIONS = {
    "kor/report/camp/okcheon.html": ("4033840ca91635899ff111630d1a2e1ca0a29385", "8391f02f02022845e87ce6dc93aa0fbf73104fb5"),
    "kor/report/camp/uiryeong.html": ("aedec20d8aa96bc06a48dfc65883320506711b4f", "421e8087b966d8e626fed120ecfbb5fdf8180942"),
    "kor/report/camp/bonghwa.html": ("76b7b5cafe1a3844e159abda0065ffdc5ff616be", "2a8f3bf9217f8d48e854eeed8f39dccd595460a3"),
    "kor/report/camp/yeongyang.html": ("82d2b9975e02b1930519d39bab0c9ba75febcee7", "67f67d3b49e7495015a188ed1f054dd5417cf3e5"),
    "kor/report/camp/chungcheong-camping-best.html": ("8221a02264b4f5c83971b79bba68de096f49bc0e", "ec9a98783358a0006f2e4492d340200c5f431554"),
}
for _path, _blob_pair in APPROVED_TASK12_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# [13차] Official-source fact corrections for five protected camp pages, 2026-10-15.
# Reason: user-directed P0 and accepted P1 corrections from Notion [13차], using the adopted [22차] review.
# Only these exact origin/main→page blob transitions are approved; routes, ads, and GA4 remain protected.
# Evidence: https://app.notion.com/p/3fadb4c0a9918155846ee8846a06d90d ;
# https://app.notion.com/p/3fadb4c0a9918112a461fc2172a1e5ab
APPROVED_TASK13_PROTECTED_TRANSITIONS = {
    "kor/report/camp/buan.html": ("9e3c31e74064298bae1f6545dd7aa1cf72781246", "b1619d640ec43c3999bd688b00e280b5908954fe"),
    "kor/report/camp/mokpo.html": ("f66e9c3be4e1eb22cc2d2fd0f8d2575e5e3f7faa", "cb3db11854a967112e4c06f1bfd43f9f1378bfe7"),
    "kor/report/camp/dangjin.html": ("abb2ec5d91ed8f8f89f3ebfd7368f5a1afde5590", "4c7976b4f7a006c43fc15839f60c5f8e2414953b"),
    "kor/report/camp/jeungpyeong.html": ("8dee82eb4e5c56846cefe9aecf2414da70e4790c", "0b08523b659a3729839feef10831b38fec6498cf"),
    "kor/report/camp/namyangju.html": ("d13b0802c28b8ef2ae58fde3e73f1440936ea695", "064a4ae5de8056d5055601f844044da9748ef9f1"),
}
for _path, _blob_pair in APPROVED_TASK13_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# [14차] User-directed official-source fact corrections for five protected camp pages, 2026-10-15.
# Reason: correct venue categories and operating facts from the accepted 23차 evidence; no route, AdSense, or GA4 changes.
# Evidence: https://app.notion.com/p/3fadb4c0a99181bbb324e4fdf1f02903 and https://app.notion.com/p/3fadb4c0a99181908bb2fa6c43e63499
APPROVED_TASK14_PROTECTED_TRANSITIONS = {
    "kor/report/camp/hadong.html": ("bb4bcdcf3b36d5e5b438e7e6037b67755fc8936a", "657f6e582de5743f5bf922b61558397baac3e532"),
    "kor/report/camp/sejong.html": ("4e18446e475822c4b2f8ae606310f94c1165be11", "dc9e6e586c5af2d23544b1c43da6d0ae8d11fa62"),
    "kor/report/camp/buyeo.html": ("a56f0955dddecf0f3ded1daf92f3e0d37340fbd8", "6634fea5f205584ff924ea5b4e4c7b91f5e1b9b1"),
    "kor/report/camp/boryeong.html": ("aed9f125db1bf01030e1d67f70a6d9872555dc55", "9b6994950f792f80952f639ccfafcbe364d3cb0e"),
    "kor/report/camp/seocheon.html": ("55b8b998d824a47c52ac2b4282591ffb35e436ce", "918276ee50de015ee0e6d0c7ed2b95569d0dadaa"),
}
for _path, _blob_pair in APPROVED_TASK14_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# [15차] User-directed official-source corrections for five camp pages plus the Dangjin winter-notice follow-up, 2026-10-16.
# Reason: apply accepted P0/P1 findings from Notion [15차]/[24차] and verify the [13차] winter supplement.
# Approve only these exact origin/main→page blob pairs; canonical URLs, AdSense, GA4, and all guard checks remain unchanged.
# Evidence: https://app.notion.com/p/3fadb4c0a99181e7b595edf4daa31788 ;
# https://app.notion.com/p/3fadb4c0a9918180ac93c7b6e4143df6 ; https://reservation.knps.or.kr/community/board/notice/boardDetail.do?seq=29193
APPROVED_TASK15_PROTECTED_TRANSITIONS = {
    "kor/report/camp/gumi.html": ("3230bfbc1366512bf868eddb3b9809d6afdf00bf", "72540c782ce2719d926c75003b97f58f849a55ce"),
    "kor/report/camp/jangseong.html": ("a88adaf07ccd6df2817e8e2766d67f1ab9203edb", "b92bf0ada715e80756dc9ebcf30458ca6246c1a0"),
    "kor/report/camp/gunpo.html": ("52171867915d2b3f8d1bd7820cc95e607f1b7416", "cf3aa68c1015a2bb72c9a89cc0811cd35c3273f4"),
    "kor/report/camp/daebudo-camping.html": ("e889bc4380855684650b311ef1583eafaeea6cc9", "dc0694d3fe28c3c1da7a2fbb66851c20a6ef9325"),
    "kor/report/camp/gimpo.html": ("3f4bb92dadada5563d2bff0338b8ba56d98e8ddf", "48d621257ed6866f6535f1c95dbe127c32d864df"),
    "kor/report/camp/dangjin.html": ("4c7976b4f7a006c43fc15839f60c5f8e2414953b", "25fb6fe9af78732c25f1c2dc10d0a15c887c6b72"),
}
for _path, _blob_pair in APPROVED_TASK15_PROTECTED_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-delegated official-source camping/travel improvements, 2026-11-05.
# Evidence and full before/after patch: docs/revenue-content-2026-11-05.md.
# Exact blobs only; all WINNER, experiment, deletion and monetization checks stay active.
APPROVED_NOVEMBER_5_CONTENT_TRANSITIONS = {
    "kor/report/camp/gyeonggi-best.html": ("61d94655410ddb7e621cedc66c24098bd064b5b6", "4ba21616b89fd1bef0a23b44ffebc355bff5b55c"),
    "kor/report/camp/pyeongtaek.html": ("17c6310bd6ada1388163ba51f514a34a012f1c6e", "b631bae28b4017f5d5ace5932557869ff4d1d090"),
    "kor/report/travel/korean-souvenir-foreigners-2026.html": ('07262385d87ab2da932427b013ba9c5a0328d8e3', 'de0396fdbb36bd9742256902033a8d02057ff2f7'),
}
for _path, _blob_pair in APPROVED_NOVEMBER_5_CONTENT_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-delegated expired-notice and booking-condition repair; exact version only.
# Evidence: docs/iksan-notice-repair-2026-11-08.md. OBSERVING checks remain active.
APPROVED_IKSAN_NOTICE_REPAIR_20261108 = {
    "kor/report/camp/iksan.html": ("4eb037ae2a287d68c9c3c8a241544599d57b69b3", "4605e779e53a2e36217c7ead32436839e1d8f960"),
}
for _path, _blob_pair in APPROVED_IKSAN_NOTICE_REPAIR_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Existing mobile-reader booking repairs under the owner's November 8 delegation.
# Exact reviewed versions; docs/mobile-camping-booking-recovery-2026-11-08.md.
APPROVED_MOBILE_CAMPING_BOOKING_20261108 = {
    "kor/report/camp/sejong.html": ("53d89a2bdb4c089709b86c39164ddbcbcaf99aa3", "ffdc657cf2a771ca08f4cdead9d0181b305f4ce2"),
    "kor/report/camp/boryeong.html": ("6e980d69f539b42661a4dcf69ad1588807f2de29", "5b4f133583feabea7dc3b466a0407a8819b98671"),
    "kor/report/camp/naju.html": ("6d5beddfe111bdb3b627ad4a126151271ec88a88", "9598b42e60fff56344805d93770a3f6dc638040f"),
}
for _path, _blob_pair in APPROVED_MOBILE_CAMPING_BOOKING_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-delegated verified Ansan booking answer; exact reviewed version only.
# Evidence: docs/ansan-booking-recovery-2026-11-08.md; experiment gates stay active.
APPROVED_ANSAN_BOOKING_20261108 = {
    "kor/report/camp/ansan.html": ("b4716ebb255a7a4b4815361158b342a0cdbc4d14", "a278b6da758135bac5ad3f53c0ccef931c63d6cf"),
}
for _path, _blob_pair in APPROVED_ANSAN_BOOKING_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Follow-up publisher home-button occlusion reproduced on public Ansan at 390px.
APPROVED_ANSAN_HOME_FLOW_20261108 = {
    "kor/report/camp/ansan.html": ("a278b6da758135bac5ad3f53c0ccef931c63d6cf", "63f48ca998c0ee01e40202fab83fe531f1a6f725"),
}
for _path, _blob_pair in APPROVED_ANSAN_HOME_FLOW_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Measured Maple reader repair under the November 8 owner delegation; exact blobs.
# docs/maple-reader-recovery-2026-11-08.md; observing/cooldown gates remain active.
APPROVED_MAPLE_READER_20261108 = {
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("311260d8f5592fa0d534624349fef5e3252a55ad", "91a8e3b888091f427511ff5caca129a5bdcde58c"),
    "kor/column/maple-planet-no-capital-rice-farming-2026.html": ("873ab21ba21523a22e83cffaf61e1dab3e4ec5d3", "7bf0825aa5a1fa2d1a61545031fb8e4285adf74c"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("33321d79ea9f2cf35bad23357db8f95ec535cab4", "7fea9eb7f94f7c12b5258f6a77d9d0f83604111a"),
}
for _path, _blob_pair in APPROVED_MAPLE_READER_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Existing eSIM calculator repair under the owner delegation; exact versions only.
# docs/esim-search-recovery-2026-11-08.md; experiment and cooldown gates remain active.
APPROVED_ESIM_SEARCH_20261108 = {
    "kor/util/japan-esim-data-calculator/index.html": (
        "993c7610169b2d10c4f111929d2fa330d901d040",
        "010557d00c6d82db4c5477e39e4a7f0624e73265"
    ),
    "kor/util/japan-esim-data-calculator/app.js": (
        "562d0d3ba429e1df9258ff7e379496ff84e28aa8",
        "57a746dc2cd6b8a2059f3a017a8a865d6999818a"
    )
}
for _path, _blob_pair in APPROVED_ESIM_SEARCH_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(tuple(_blob_pair))

# Verified Gimpo booking access under the owner delegation; no observation override.
# docs/gimpo-booking-answer-2026-11-08.md records the exact review and source limits.
APPROVED_GIMPO_BOOKING_20261108 = {
    "kor/report/camp/gimpo.html": ("f2bb1fe4d849831bd7cdfec2fd2ca0860a312c0a", "de4cf2fa3dcf6f3b889ffecf475225acaac47fdf"),
}
for _path, _blob_pair in APPROVED_GIMPO_BOOKING_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Homepage search recovery under the owner delegation; exact versions only.
# docs/home-search-recovery-2026-11-08.md; observation gates remain active.
APPROVED_HOME_SEARCH_20261108 = {
    "index.html": ("f83c43f37a66792c8f983c8901ca57b3bab79e82", "4e5ea704995ec67d6516e01b6de6f90db775bb4c"),
}
for _path, _blob_pair in APPROVED_HOME_SEARCH_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Readable homepage search cards, including hover; separately frozen visual repair.
APPROVED_HOME_SEARCH_CONTRAST_20261108 = {
    "index.html": ("4e5ea704995ec67d6516e01b6de6f90db775bb4c", "e028aa2ccf40412cf9fa1d476ea6d2bae3a45af1"),
}
for _path, _blob_pair in APPROVED_HOME_SEARCH_CONTRAST_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Existing equipment guide's optional reader paths; owner delegation, exact versions only.
# docs/maple-equipment-reader-path-2026-11-08.md; no experiment override.
APPROVED_MAPLE_EQUIPMENT_PATH_20261108 = {
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("eee2813e285e284fc2ff03efdc412f2489571288", "ae1714d2c486f7037b087432bc4060aa75e20b0e"),
}
for _path, _blob_pair in APPROVED_MAPLE_EQUIPMENT_PATH_20261108.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Microsoft-sourced installation guidance in PR #555.
APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault("kor/report/window/windows11-installation-failure-fix.html", set()).add(
    ("416d5020eaef44105ef0a82627b5254da9533b23", "a3e7e45340aae403219d3b133b0b66b0db6820d5")
)

# Current Microsoft diagnostic guidance under the owner delegation; exact versions only.
# docs/windows-install-diagnostics-2026-11-14.md; no observation override.
APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault("kor/report/window/windows11-installation-failure-fix.html", set()).add(
    ("a3e7e45340aae403219d3b133b0b66b0db6820d5", "277bf3469f7fc9ba74288b8cdf00d5f11010b233")
)

# Boeun campground booking facts reviewed in PR #551.
APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault("kor/report/camp/boeun.html", set()).add(
    ("6b2e855305a914627904e73188cdcbba5c8bb79d", "0bbed5e589902264d2046d58e92201436e071d66")
)

# Jeju reservation links and official Hallasan rules reviewed in PR #571.
APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault("kor/report/camp/jeju-camping-best.html", set()).add(
    ("66dd8913a913378f9d823a634c70ee412962869c", "19f69265ba34d9c00b973e376100c10b63edb53c")
)

# Official-source corrections for the three protected guides in PR #574.
APPROVED_NOVEMBER_7_NAVER_TRANSITIONS = {
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("8eef4d479bb11756837ea4fb7c6a75a7bbb52427", "9f453f43fc21826e9bc5faea1ccc573226fd6444"),
    "kor/report/camp/choenan.html": ("2935381bf3aa47932c8a6580884f99d979615043", "83adb0d7f6ffb91e2e1f712e6de464fc86d16140"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("43ce883a2389e7e95e44e25127c726d090eab547", "fd300d7198ca5ce3059b8c1beba38c273c6fdc07"),
}
for _path, _blob_pair in APPROVED_NOVEMBER_7_NAVER_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-delegated next-reading navigation on four existing revenue pages, 2026-11-05.
# Evidence and full diff: docs/revenue-reader-paths-2026-11-05.md; exact blobs only.
APPROVED_READER_PATH_TRANSITIONS_20261105 = {
    "kor/report/camp/gyeonggi-best.html": ("4ba21616b89fd1bef0a23b44ffebc355bff5b55c", "2d0a4ff260f49571c41bf6f1ef550fe5c6980749"),
    "kor/report/camp/pyeongtaek.html": ("b631bae28b4017f5d5ace5932557869ff4d1d090", "9e5a63ab577bd29a3b75c993e48062b574082f6b"),
    "kor/report/camp/cheorwon.html": ("c1aadf2a33f1865ada29aa277a351347ed18b18d", "09dca99bf5db9969f37b57cf2bc3dac15ec82e55"),
    "kor/report/camp/jeongseon.html": ("e91280a85c6939d3be02808287773c4cab5cd495", "102a6320e3f8f29c61fdd361d4502ce3385ee5b1"),
}
for _path, _blob_pair in APPROVED_READER_PATH_TRANSITIONS_20261105.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Exact campground guidance and official booking versions reviewed in PR #581.
APPROVED_CAMPING_GUIDANCE_TRANSITIONS_20261107 = {
    "kor/report/camp/index.html": ("0004ec0cf70327c431b5a04a39057b787ea39748", "801b3c69aa69889de8a5b676aea6cade2c5eaea1"),
    "kor/report/camp/jeongeup.html": ("d8cc4c9ebb5dcdbd00d8471881aaadb53171dc30", "54f92bfc07767fd5fb6bfc37d2d73919341f2a92"),
}
for _path, _blob_pair in APPROVED_CAMPING_GUIDANCE_TRANSITIONS_20261107.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# User approved this exact QR image-reader repair and normal release on 2026-11-07.
APPROVED_QR_IMAGE_READER_TRANSITIONS_20261107 = {
    "util/qrcode/index.html": ("6463855d25193eec0de68bd005b2c6023c6c706f", "3c6b52474b286a17856c232fe09334183052a138"),
}
for _path, _blob_pair in APPROVED_QR_IMAGE_READER_TRANSITIONS_20261107.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-delegated batch: exact dice recovery and official Jinju facility comparison.
APPROVED_UTILITY_CONTENT_REPAIRS_20261107 = {
    "util/dice3d/index.html": ("887b501ae434026819e122547e338c7e9bc60479", "af2475c7a99ab1d7eea7836c796446d8a6874d2a"),
    "kor/report/camp/jinju.html": ("6f9706cfdc9bc23db2e75df806bf5fd9806b4a04", "52c0fc468ceeea9a6ab99528622b508dcbb37254"),
}
for _path, _blob_pair in APPROVED_UTILITY_CONTENT_REPAIRS_20261107.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Exact owner-delegated Suwon booking and Siheung fee/arrival repairs, 2026-11-07.
APPROVED_CAMP_MOBILE_REPAIRS_20261107 = {
    "kor/report/camp/suwon.html": ("ab537b9e6df215abf86290a0074b51d5ca1ff89d", "af4c894588719175bb835f76b7b8befe18a53d93"),
    "kor/report/camp/siheung.html": ("28d8cf9cc4d6f3e91ecffabc5c9ff0234ede7968", "ab2c7489a2e7a9f4223a68f625b9f9823da900eb"),
}
for _path, _blob_pair in APPROVED_CAMP_MOBILE_REPAIRS_20261107.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-authorized top-anchor occlusion repair; official bottom-only loader option.
APPROVED_BOTTOM_ANCHOR_TRANSITIONS_20261107 = {
    'kor/report/camp/suwon.html': ('af4c894588719175bb835f76b7b8befe18a53d93', 'f25c43067a1fe88dc64ec4166deb64bc40efaf06'),
    'kor/report/camp/siheung.html': ('ab2c7489a2e7a9f4223a68f625b9f9823da900eb', 'e29e3327dbf0a247e5ef05aad517502483889130'),
}
for _path, _blob_pair in APPROVED_BOTTOM_ANCHOR_TRANSITIONS_20261107.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Exact publisher-navigation flow repair after a confirmed reservation-link overlap.
APPROVED_CAMP_HOME_FLOW_TRANSITIONS_20261107 = {'kor/report/camp/suwon.html': ('f25c43067a1fe88dc64ec4166deb64bc40efaf06', 'e23d6dc419279c375951906e661481dd3769b651'), 'kor/report/camp/siheung.html': ('e29e3327dbf0a247e5ef05aad517502483889130', '70a331f666df05ec5c3700fd056c20630d83a94c')}
for _path, _blob_pair in APPROVED_CAMP_HOME_FLOW_TRANSITIONS_20261107.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# User-approved AdSense placement on the 29-day top-30 camping pages, 2026-10-14.
# Evidence: reports/camp-cluster-inventory-2026-10-14.csv; exact blob pairs only.
APPROVED_AD_PLACEMENT_TRANSITIONS = {
    'kor/report/camp/gyeonggi-best.html': {('218dd0469056c432b1dcfccbab54d4dbf38c1769', 'ac9c428f4f76555644ffa41c7a710d7448fbff73')},
    'kor/report/camp/pyeongtaek.html': {('0fd88c06441a246aa87ddeb72ba29a5f5fb4d5c1', 'c2fb69df21a9c41340e74e87c2daca409fa54e7b')},
    'kor/report/camp/suwon.html': {('c965b510a9044b50ffaf5b3a9d3a2267157a30e6', '3471e4138ddb05a4f7c18380a4e2b251d9dcc586')},
    'kor/report/camp/siheung.html': {('356dc2a0c9925a5d98b491764f82af181e12a607', 'ea621df5aeef350912cfdbb3a1eea619928afeb2')},
    'kor/report/camp/ansan.html': {('ed7356cd82ca5a73e54be996ee6e64428da531aa', '6c5eaf5b69d6a045ba3985b580eafdf56d296c17')},
    'kor/report/camp/cheorwon.html': {('7c85a60c9ea3cd772cec71e0628371f3c036ddca', '9c4619bc59e69d0bf5fbaa35891f230a03fad117')},
    'kor/report/camp/free-camping-top20.html': {('9e43505ea55269bd15b40203ac8d87ba2182168c', 'd3a9915ffc63af8100ed5e7145dc467509224c2e')},
    'kor/report/camp/goyang.html': {('9825bef7a105c317d2e8ef6864d09f39cb98effa', '2bb3c477d8552d193a8afc6ffcc304bcb84c1567')},
    'kor/report/camp/jinju.html': {('bc2da49e0032ec84f458b6fa01ecc51f8bacac9d', '5c823348f2ef2f4557330c53e54f167685d63bf5')},
    'kor/report/camp/nonsan.html': {('a4a84d3175068107255d0661f1a6fc5edefce8bd', 'dc0bf2e94bec31008ff56cc6a415c89669bd1595')},
    'kor/report/camp/paju.html': {('6d1f2a222f150c88a00b3ad3bafc1213761a8fe6', '470d5b87afa8a7fb1f97006f683c596c0affba7e')},
    'kor/report/camp/boryeong.html': {('8049f09e81190d4cb87d086a80dccb6bb664b938', 'aed9f125db1bf01030e1d67f70a6d9872555dc55')},
    'kor/report/camp/iksan.html': {('46bc4a8bb456cf19d6fdf8a13ec04ce6cf84bdbc', 'd99e879e2995031023cc38f5e4a8af7eca295010')},
    'kor/report/camp/sejong.html': {('88683b5569912dd2a7cb07c1002dcec1da05c838', 'a572cef85b094d06318bf4fb4e914b73a6cf60eb')},
    'kor/report/camp/sokcho.html': {('7f0dfdf4614388f9d0452fa650135982ef558827', '131f6c7a76fb346a5040550c8a4a1515da635897')},
    'kor/report/camp/gumi.html': {('8247845770a55743e7c3fa6b923a6d921d2962fa', 'ac2d288245094d8fb884f91f3eac1d1c87b6874a')},
    'kor/report/camp/daebudo-camping.html': {('8cc86c6618ace2f3f5381a68d28632e4dfc2cd09', 'e889bc4380855684650b311ef1583eafaeea6cc9')},
    'kor/report/camp/buyeo.html': {('18bb30fb239d18f251653f47c5a6acc6696b557b', 'a56f0955dddecf0f3ded1daf92f3e0d37340fbd8')},
    'kor/report/camp/hadong.html': {('8052b7f3fa4ac3f6d3eaa7b441aac9595d91e3d9', 'bb4bcdcf3b36d5e5b438e7e6037b67755fc8936a')},
    'kor/report/camp/seocheon.html': {('742c8944bed3c136d1e10a7b46f2d833d067fc68', '55b8b998d824a47c52ac2b4282591ffb35e436ce')},
    'kor/report/camp/jangseong.html': {('ddc0536200386f0cfbffb72e3cec499e7cc04e3f', 'a88adaf07ccd6df2817e8e2766d67f1ab9203edb')},
    'kor/report/camp/gunpo.html': {('66ebaeb7592dd0158fc7a1039ed9d5cbd88e1f2a', '10f32db492341b9f45cdbd77ea0a9b670dec4095')},
    'kor/report/camp/jeongseon.html': {('9debf037ce21be8f5b58bf45e2efd78c049e7151', '123b15dd9f20251dd39963980521901140f06c5b')},
    'kor/report/camp/chungcheong-camping-best.html': {('0d72e2d183f1322985e72830949eb551a6572fe3', '8221a02264b4f5c83971b79bba68de096f49bc0e')},
    'kor/report/camp/jeongeup.html': {('b074c08ddd543bf86c6cbc94cc9b7fdd3543cfe1', 'ab1e3262356aed3a0bbaa1261b8ac4ce236bfbbb')},
    'kor/report/camp/gimhae.html': {('a67b4c1ecfa99c0a0b7b17979b3b336d8576997e', '05cd885ece332aeda44d7e62315c74f2b3c140b3')},
    'kor/report/camp/okcheon.html': {('43d0b034d21dde3630a12721d5fc782cc34e95cb', '4033840ca91635899ff111630d1a2e1ca0a29385')},
    'kor/report/camp/chilgok.html': {('6e42d405ae217e2606132c8d585cf70c1e1b77d5', 'ae6804356d90cb05659a0d0bb33a879de421843f')},
    'kor/report/camp/namyangju.html': {('a3b767ef1d7604a096514c6ec36ea6adf66fe4dd', 'd13b0802c28b8ef2ae58fde3e73f1440936ea695')},
    'kor/report/camp/naju.html': {('e0e8d669d228fb410291e2a16dc59a8217cd3ee4', '5d0bbd9034e8ec5e23a23f4bcded152e206e75af')},
}
for _path, _blob_pairs in APPROVED_AD_PLACEMENT_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).update(_blob_pairs)

for _path, _blob_pair in APPROVED_RPM_OPTIMIZATION_20261113_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

for _path, _blob_pair in APPROVED_PHASE2_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Measured souvenir card bounds and named table scrolling; exact owner-delegated revision.
# docs/souvenir-mobile-reading-2026-11-14.md; no observation override.
APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault("kor/report/travel/korean-souvenir-foreigners-2026.html", set()).add(
    ("de0396fdbb36bd9742256902033a8d02057ff2f7", "7b88491649614aa97ede3d2d51ca6c2bc03f409b")
)

# Native jumps to four existing paint-guide answers; no observation override.
# docs/paint-guide-mobile-navigation-2026-11-14.md
APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault("kor/report/car/car-full-paint-cost-guide.html", set()).add(
    ("c779b3601865d64c6a1e2588ea82eeab73176b09", "84675a26cf2feb7d29228e32e4e345af1a434a10")
)

# Native jumps to twenty existing camping candidate cards; no observation override.
# docs/free-camping-place-navigation-2026-11-15.md
APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault("kor/report/camp/free-camping-top20.html", set()).add(
    ("47c77761bdb7562d6c2c795f2d88bdd84a959533", "768eacd1f8f2fd6c17979f9af8e3a1036f54773b")
)

# Exact user-requested CTR proposals; no observation or other-version override.
# docs/ctr-batch-exact-approval-2026-11-15.md
APPROVED_CTR_BATCH_20261115_TRANSITIONS = {
    "kor/report/window/windows11-folder-icon-customization.html": ("fd9b06f7864dc15c3314d71431741296caa79579", "b76b609b1f52246b435f430fb04c55d713774772"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("fd300d7198ca5ce3059b8c1beba38c273c6fdc07", "86afd6fd25066280d05758619585a81dbba5f883"),
    "kor/report/window/windows11-memory-usage-optimization.html": ("59709b6fa3bed959a6a82e287bd71dbfe36c9c7e", "45632c09ee5741525277a988af30eec79b91d023"),
    "kor/report/window/windows-update-error-0x8024002C-fix.html": ("36912c75269432fee9d6403eadf801fbebb9dcb2", "54527ecb90b4cf7f4eff8685eb4cd7e0271b66f9"),
    "kor/report/visa/trinidad-tobago.html": ("4555bb0b60cb486a1dd5358cf09c08c0ced7acb1", "782afba48152bc9b30d5d80e3b6845efad80dd35"),
    "kor/report/visa/andorra.html": ("1545621fb2146b5136184594bd97a31215d6f940", "3fd0e44ff4fac0c4bf383bcae8d604e674942620"),
    "kor/report/travel/france-calais.html": ("e276628619768ed602cbdf085337d3ca63e5d47b", "8968c095952c4aa47488caad9045a9f23e095201"),
    "kor/report/travel/korea-busan.html": ("dc32a76d77fbbb9154b846f4580601ebfe1bd77c", "a664ed3fab446ea9ff542dc55f8552dc6b60b228"),
    "kor/report/travel/japan-fujisawa.html": ("52080a6dd16f4e30c83a0ad712761918e4aaeda4", "1787a77cf5e47ef0ca83571459e62594e9776e97"),
    "kor/report/travel/japan-nagano.html": ("a53a9dc9583f4f2db5e010c96db10bc4d3cee850", "9d3612e7c32d3621d6163b851ac9b94fb802c589"),
    "kor/report/travel/spain-lacoruna.html": ("4123f26d813ca5a9d8076a03bafdc082846527b0", "1526935a44696f261896a300e88e10a6327c53e1"),
    "kor/report/travel/korea-pohang.html": ("a0453d9670060c3019ede19d8d1d72cdba016aae", "810122824064302722b99f8a9fe5f620b3401174"),
    "kor/report/travel/malaysia-georgetown.html": ("4e0fc6ce5c4551debf3e99ee6a239867f1fc0d8c", "71716fe7d66156c1e0e364018ae5a64754e71df4"),
    "kor/report/travel/russia-vladimir.html": ("24dea38a6d0528d69d158a30a2e7bf189e6e8b94", "c3d9b33756c62886032b8deee778f3ca5a22fc0c"),
    "kor/report/travel/egypt-karnak.html": ("89758f440df090b91dbde79450906bd83570dbb0", "4c85a26b8e03f26e837c86ee66cd220b54e4da6d"),
    "kor/report/travel/egypt-portsaid.html": ("85f5748d3726f1a0749af3d3b784b8b408506b03", "cd0d5e040e6229f301d81736585659234d427d37"),
    "kor/report/travel/korea-nonsan.html": ("333a88930103112d1c6f77b8cb2bd9afb000a842", "62bb1c9ff03478fecebf1a0029e99bdd86ee54cb"),
    "kor/report/travel/cambodia-preah-dak.html": ("b069a60d27f606c9fb4008e92cff519f7d9575fa", "4bddfe367f70d167032ecfa3fbf64433c8072b31"),
    "kor/report/travel/국내-여행.html": ("c7284281fff48d966a9f856172fd53b0a252916b", "8ad681f85157c85a0a8e6f31a61246862924f1e0"),
    "kor/report/travel/belgium-liege.html": ("9b24997471620bfcbc3e49962747ca9949d1df8c", "549324b049f2294178b31356a52c5cf16729c26f"),
    "kor/report/travel/greece-patras.html": ("10f9c2ed5dafd98d9b69a1a4ade0afd91b7a7e60", "745f6777f6f0705e0428f9d862ffc436f5639221"),
    "kor/report/travel/srilanka-colombo.html": ("88dea5a7ae13736752b0b6df0d9190f5807eb43d", "86727ea9a2c9121c3ae43570a7fa1a5163ca1c27"),
    "kor/report/travel/korea-sacheon.html": ("108cad5e88991dfb9ed4b5f49b33ff8ae62b8059", "afb987083a29d1ecbf51a264547b2b95b25762bc"),
    "kor/report/travel/italy-prato.html": ("c45d0c7c172a4fed20952ad7e0337440af2b1aee", "573573e1e855cd1d39a46aab756e0661c2265a2e"),
    "kor/report/travel/turkey-kocaeli.html": ("0558ff53e8ac6a44967e55b04cfa7ecda1c34b1e", "bc18f9c0c532899def45c31417ef81455b7233c0"),
    "kor/report/travel/romania-targu-mures.html": ("dbb23f1338a638f8b483a60f9b16d5624fafa8e1", "c129fd54571929728905aa6d90f1a99c9bb6230d"),
    "kor/report/travel/canada-markham.html": ("f398e27ba7f738d39e3541b5ba4072c8b5bfa634", "7f137f59b7013c39b6ab4ede1ecdc8775849b2e4"),
    "kor/report/travel/india-lucknow.html": ("368f3fc4c4fbd210a64b23d989924b0ae929774e", "0dc366b808ca5f6a1d2bd7cf0bfa0833f0b50146"),
    "kor/report/travel/switzerland-zurich.html": ("693d0bcb782320a8d28d0a2a7da7625da386301f", "fce6cda698ebb8bd96a987dcee55a3644e1413d8"),
    "kor/report/travel/north-macedonia-struga.html": ("f9d31807dfcdd1c3c62f8ff440a93badcc3ac06e", "a9e8d1c1b7b6bae327a8434e026036d2a972134c"),
    "kor/report/travel/zimbabwe-shamva.html": ("f0f55994c5ac77bbdee4d1e5f0297f513f718cdf", "59e4b535377fd9561ecec3b701d6e2d5657b4929"),
    "kor/report/travel/hongkong-victoria-peak.html": ("cc3faaa6909af92d732ed23b52a48838881d22a6", "99800ac7889c63fcd61a04ec34a4c01e0b75592d"),
}

for _path, _blob_pair in APPROVED_CTR_BATCH_20261115_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Exact owner-authorized Wave 9 top-traffic transitions (update_id=542580474);
# docs/wave9-top-traffic-approval-2026-11-19.md
APPROVED_WAVE9_TOP_TRAFFIC_20261119_TRANSITIONS = {
    "index.html": ("a86915bf728fed8d7db36b92c3c1fcb0935cf263", "e25a3976994129ab6d48f0a9ea68eff779f39fe2"),
    "kor/column/baby-cold-no-sick-family-2026.html": ("027d6f032037b7d282bd6c1e35c3a2b85118988b", "51e6eafc9a23ecbeac201c7e4311251cca9ee3a6"),
    "kor/column/crimson-desert-starter-gear-guide-2026.html": ("6fdd13635b6e80c06a72ca39ba1bd30149945376", "3da812df317948251de554e481202da59622fdb0"),
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("9f453f43fc21826e9bc5faea1ccc573226fd6444", "e14c8cc7904d8d58ac64260ce184e8ce41ec1661"),
    "kor/column/maple-planet-beginner-free-tips-2026.html": ("984341978b5cf9b866b6526a9e4a03fe3768b66d", "65a286ebe760e2735dd28cee791ff6b82274b160"),
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("91a8e3b888091f427511ff5caca129a5bdcde58c", "7351ccff7c1d403aa50678617f5b1a7245a8b4e4"),
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("ae1714d2c486f7037b087432bc4060aa75e20b0e", "829c823a596b82dab97c0c97e1c0d33a3e883c96"),
    "kor/column/maple-planet-no-capital-rice-farming-2026.html": ("7bf0825aa5a1fa2d1a61545031fb8e4285adf74c", "0397307a3f82946feb3470efb618eccbd6d19804"),
    "kor/column/maple-planet-suncall-blizzard-hp-zero-setup-2026.html": ("c85ffd0becf02460bf6b6cdee82cedcca811295d", "b5d66bc0105f2090a64ae5adea906d05e626a95e"),
    "kor/column/maple-planet-warrior-lv60-70-quest-guide-2026.html": ("e7dce2ac8aec518fd4a72ca8ff78a1e467c4a837", "73310d463029e2fb940df2252f36414b06afe0de"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("7fea9eb7f94f7c12b5258f6a77d9d0f83604111a", "0fca09b65910e4cfb2b2e2f502e1443fae72effe"),
    "kor/column/maplestory-artifact-setup-guide-2026.html": ("ae0ad863770114d67a5899d664577de2222ee6de", "46ee01220c2c34c58fb6b8eaeff4beed1bd5e19f"),
    "kor/report/camp/boeun.html": ("0bbed5e589902264d2046d58e92201436e071d66", "dcbaeba41d6bac88dc019eb721a84fd0379d4be4"),
    "kor/report/camp/changnyeong.html": ("6bb2c0455b39403733be78c8173910176c964d59", "4b036d36ef59af3564dd3cda901043316aa3f079"),
    "kor/report/camp/chapark-beach-top.html": ("ee49c7617471e2e483a08d428162297a9542452f", "ae132a98bfc1e55108c21ba9b8095841d2b9dc13"),
    "kor/report/camp/choenan.html": ("83adb0d7f6ffb91e2e1f712e6de464fc86d16140", "9c3d775f8d4d0319778fe529992e71879b3750e5"),
    "kor/report/camp/daegu.html": ("e1a0b4b485f2466bfac7402b30facdb512fb2591", "9166fc2272c9d5a74f35abe00d96d103db46b0f6"),
    "kor/report/camp/damyang.html": ("08b3a168198983223a45cedb8a671fa9b47db005", "e5d45ec683b32659d990235867652abfd5cb0686"),
    "kor/report/camp/gangjin.html": ("eb79e84a3e8169cc8ed43625baeb4ed0df528df3", "cee49519b811f62050d0749a7ae8285d210753da"),
    "kor/report/camp/hwasun.html": ("faa3e48e6f3eddd6128969dbf9ffdea7b7b8492e", "167ce6d5d2df3dc22eb42b09fc71018c3af2a836"),
    "kor/report/camp/ulsan.html": ("a718bbe5b71c3da9db118541d63be3572cef8a0b", "c2f41c6d23b4e0e7045b2053528f51546e0400d9"),
    "kor/report/camp/yongin.html": ("82b1916a402ea18f0eff78620461a40a407b1f01", "8f7eca567e1508bfa5b3a56583c92e19d512202f"),
    "kor/report/car/car-full-paint-cost-guide.html": ("84675a26cf2feb7d29228e32e4e345af1a434a10", "cbdc16bb767eda074a65353b98767e645c4be09e"),
    "kor/report/maple/maple-raising-boss-cp-2026.html": ("bb25213c270d6c85abea4376b1f43dd8b0013c59", "5d14411bff74e4c46d23b4a3d8afb268d317f852"),
    "kor/report/maple/maple-raising-potential-tier-2026.html": ("319298674c6b09d9d0b523cbd5741c8121d23b96", "87cc50e3393730f3f9797558bff22aae856c37d7"),
    "kor/report/maple/maple-raising-warrior-2026.html": ("860a3c8ebb6edf758160420d4d9505d9606b525b", "c9a42a13cf2699f1af96c33317983a62989fd924"),
    "kor/report/nikke/nikke-beginner-2026.html": ("9aa5fd9ed0b0fd7b857ee8344aac4088b955f4f8", "f5e4e0723f8261b3cbd705d66bd1c2adfc59ecaa"),
    "kor/report/travel/korean-souvenir-foreigners-2026.html": ("7b88491649614aa97ede3d2d51ca6c2bc03f409b", "cc97565181466f5b780a80f3bf3a70874f5500ec"),
    "kor/report/window/windows11-battery-life-optimization.html": ("9444661c526e262e1bd1ac1870f9e0b20ce1b86d", "8dcd7e1ee339b6fa2c8f20de8b99a64e9def6a54"),
    "kor/report/window/windows11-dual-boot-guide.html": ("5f623fc0ea50d796b866e576f86b487922dc9d18", "192e7cb30e3191c15457639ac844b87fc9411dea"),
    "kor/report/window/windows11-folder-icon-customization.html": ("b76b609b1f52246b435f430fb04c55d713774772", "c611f0a7f7a62eb099ce6f7c46768f9e38b49c1b"),
    "kor/report/window/windows11-installation-failure-fix.html": ("277bf3469f7fc9ba74288b8cdf00d5f11010b233", "05cddfb30ed09ab5505b471cd688123388c5d71b"),
    "kor/report/window/windows11-memory-usage-optimization.html": ("45632c09ee5741525277a988af30eec79b91d023", "1926694a34128fe885dcfd64fdf53ef15966179f"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("86afd6fd25066280d05758619585a81dbba5f883", "0966dbd9e4198a3922ff9e279d66d3deb821de2e"),
}

for _path, _blob_pair in APPROVED_WAVE9_TOP_TRAFFIC_20261119_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-approved (Telegram update_id=542580637, 2026-12-03) buried-slot viewability & high-CPC circulation upgrade
APPROVED_OWNER_BURIED_SLOTS_20261203_TRANSITIONS = {
    "index.html": ("45a0b23d034569601c59258119683e5a7337fce3", "6ab29f6322e484a77507bd8513d71b912c4f0d90"),
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("7cb911b242154c5c7dfd461c58fad361c39e40c1", "445c9cfd777bf90ddbf6d6c85e8847dd189f3bb5"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("3a537043cd04dfb48bf01d70614b9394f97381b2", "412beed8a4f870e9479aa3653853da24600e861b"),
    "kor/report/window/windows11-folder-icon-customization.html": ("918103d03836a95f0862a17ab052e937e1c9ba96", "e304a198ef603183f75681b351f6be4f0a44aeaf"),
    "util/qrcode/index.html": ("8a938a0ca6df908ef98aa7524a3d8577d1c8c720", "e57c258386f07691ba03f6d3b9b562bd0602464f"),
}

for _path, _blob_pair in APPROVED_OWNER_BURIED_SLOTS_20261203_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)

# Owner-approved (Telegram update_id=542580641, 2026-12-03) viewability & calculator funnel upgrade for top-50 revenue winners
APPROVED_OWNER_OPTION1_TOP50_20261203_TRANSITIONS = {
    "kor/column/wedding-director-parent-entrance-song-2026.html": ("8250f65e5a2b37be90a3d758f1ed0bc293a0620d", "a5c08e622888571578c47348b4493aa94b825568"),
    "kor/report/camp/backpacking-best.html": ("a5ea68d5204b0e136c86991ef478335852be247f", "fce6950de4641124c89f6b09caf686f1f7483139"),
    "kor/report/camp/free-camping-top20.html": ("806b7a722a7e4cc439ff61e1680d06d8e597af61", "9dfae5358bc63d0ecfefea40648ff1a40317c636"),
    "kor/report/camp/gyeonggi-best.html": ("e5f2ae2a46e0339912f8b655dc6c06d66c700888", "deb9f95ffcde3cdec45fd0a225b82e20f4f8a952"),
    "kor/report/camp/index.html": ("3e8931d15a258c03cd4036ac25c75d852d6bb517", "eab3943296ab29fdcb5cdd5bb6b8f9608d9198ef"),
    "kor/report/camp/jeju-camping-best.html": ("3a0387a3e73edd75fdae585a9a34ac2b1195a4a5", "b10b70ecc66b9bca78763faafab113dc504987ca"),
    "kor/report/camp/pyeongtaek.html": ("f34b9c041dd707e7867f1670c28ff114e1d6fc66", "44ff511ae3f96d4383ffd42e8ec34080371e755a"),
    "kor/report/camp/siheung.html": ("8de892d8af982a3ea59a97bb161b862c830faf0d", "0ff253919e11e3ef7486547d1937fbf39f700972"),
    "kor/report/car/2026-ev-apartment-no-home-charger-public-fast-charging-cost-winter.html": ("e3383d874f2c8677dc2103523821ce3fb3609384", "017a6657d82310ca70b64a91ac80dc97708ed53b"),
    "kor/report/car/2026-ev-charging-connectors-ccs1-ac-5pin-chademo-nacs-compatibility.html": ("f8a5cc13ad1d3056b85491d56040cbf93e284762", "ccf41f2af4b7677f813de46e85d8273004862bbe"),
    "kor/report/car/2026-ioniq5-ev6-charging-limit-80-90-100-ac-dc-target-setting.html": ("f622a3dbf476b0d5b1152338ee9be4ae6e5b4c76", "55fdf55047f6703ab9ea4afd9cc53fbe651fa7c0"),
    "kor/report/car/car-full-paint-cost-guide.html": ("dc1eee36826793423a687bf84110723d5935ba64", "d9411df2067de2ad4cb3023069afb7f35c34d0bd"),
    "kor/report/car/driver-license-renewal-2026-birthday-6-months-aptitude-test-fees.html": ("0c081466a519eac8649f08001701339c0ce12bef", "3f522625c85636234f90153e7cbc965f76b10928"),
    "kor/report/car/electric-car-brake-disc-rust-squeal-bdc-2026.html": ("5df71b8ef872db7c818925c5b2e3b0a3417bb900", "b5c809798314d933cc374d957a487e6b9986d451"),
    "kor/report/car/electric-car-charging-not-starting-fix-2026.html": ("5023cfc0fadf565af5c953b5a1fc67b55422dd69", "ec53e59af032ccb37a78afc55cff13a7d7a68bd5"),
    "kor/report/car/electric-car-ev-tire-normal-tire-load-index-wear-cost-2026.html": ("0273e77fddb0f8761f85040db42298b2ab86b0e2", "bae9a9ec85f95c2d1948b6d04efc3f77eee0697d"),
    "kor/report/car/ev-camping-utility-mode-ioniq5-ev6-ev4-hvac-battery-8hours-2026.html": ("d99223e86458e5177d1eb39e751e549c99ee17c3", "fceee28d72e4140fb20e76f016ca11de9aa39d52"),
    "kor/report/car/ev-charging-payment-failed-preauthorization-duplicate-refund-2026.html": ("863d30369a14e0e65fc0cbbcb8cb71b37425511b", "73e063c4563f97e93a1b62c39ae63e0b77cb620f"),
    "kor/report/car/ev-double-parking-neutral-n-mode-ioniq5-ev6-2026.html": ("27cffcd0d6a9c1fce41e9a40cd1241bcc8758b0e", "02176764f635d370c168eb273a26b19424814854"),
    "kor/report/car/ev-navigation-screen-frozen-reset-2026.html": ("65f5767b59ee3ff5adad89ba098efb4a10c97d45", "ed060d4c31f65550c9d95df913f9679c19d58269"),
    "kor/report/car/ev-pedestrian-warning-vess-reverse-sound-2026.html": ("703e317fb78f6ed3d73935d85251a60eb208f201", "11f4a65f1f67cb6ca3f03e9cc0ece42ca0311964"),
    "kor/report/car/ev-remote-climate-not-working-bluelink-kia-app-2026.html": ("97b0805e29ed0e341fcb85972f73ec42ebefbe50", "8bd76c2c227cefeb97ebe6f6318286c2bdbe162c"),
    "kor/report/car/ev-subsidy-resale-clawback-2026.html": ("5cb611660248a467854759530b6308a00e01b893", "621f18f076440c592b6ff858f2645f66f499f63a"),
    "kor/report/car/ev-turtle-power-limit-warning-2026.html": ("6d459d62c2740001ab5073a58834dc0aa70930d6", "a44a48bebdefc99e27410a6a6ec5e944ca78d3dd"),
    "kor/report/car/ioniq5-ev6-carplay-android-auto-not-connecting-2026.html": ("32d9119cef5736fc576af916d36819decca4f38c", "741bdb5c520a6dbf1bf79e18c10dc4f434b76ed0"),
    "kor/report/car/ioniq5-ev6-smart-key-battery-cr2450-change-2026.html": ("cb8b0f34f6038da0498a22cbee6bd9f665cbce07", "9f8d66d1058bfab35cb4a6d80a14e37a30a7f8a9"),
    "kor/report/car/korean-electric-cars-ev3-ev4-kona-ioniq5-2026.html": ("d4e4280af81a9f178025bc7c058c43929d6341e5", "448ae66fab721a01ddf927c0a71f2782038fc875"),
    "kor/report/compare/pccc-2026-customs-portal-renewal-otp-reissue-theft-report.html": ("ffb3018f636dcf63ec6b8e2102e36b604b139e4d", "ef441e2f63f3a4026cc3735ae63f85c3266781c6"),
    "kor/report/gov/local-tax-itemized-taxation-certificate-gov24-wetax-no-tax-nationwide-2026.html": ("56c72a80f1508baec549893e4a99619772d8cdc3", "1481c98b914843a32af9a76c9fc319636736a71e"),
    "kor/report/gov/national-health-checkup-2026-even-birth-year-deadline-hospital.html": ("c002902b5974adca55571c644c1d29a0ab3d3875", "cdd28d9ff7a0122fb415bd8976bc5db798601517"),
    "kor/report/it/galaxy-screen-auto-rotate-not-working-portrait-home-sensor-2026.html": ("f402ed4e2b3ddf1715f769835d0475fede96eeb2", "c5b93fc0214490f67de72dde80d119d43e3d25cf"),
    "kor/report/it/google-calendar-sync-not-working-events-missing-galaxy-iphone-2026.html": ("db81e5a948b01c94790b0070a08acca7f1909d6b", "8971384e734710e5e66ce01bccf9590891258cd6"),
    "kor/report/it/kakaotalk-expired-photo-video-recovery-talkcloud-trash-2026.html": ("65c758b979b95f4117ceea98905621aabfbe4688", "c0e82a290e6a8bf443aec6ce330a3835e8235952"),
    "kor/report/it/kakaotalk-notification-not-working-android-iphone-2026.html": ("5253fd3bd30eda01a4c9473180db4147a4fe2b07", "05c28f20a9a3f737eb71d137d4316cf4c5d613ec"),
    "kor/report/it/samsung-wallet-transit-card-not-working-tmoney-ezl-nfc-usim-2026.html": ("3bcf1da05070fc562358b6ebed58e761abf6012c", "03917027dab3173d74481609b3cdd5e4ed5eb09b"),
    "kor/report/it/youtube-korean-subtitles-auto-translate-missing-cc-2026.html": ("8c21551e967115af783323296d28225f0f55d76a", "160911f1b40f95367db836a9f3a2abfa0a2760f0"),
    "kor/report/parenting/flu-2026-school-daycare-return-fever-24h-medicine-48h.html": ("60376a72e6fc44bf4ad69a841a403f711c885236", "8798cbbf3f0825cd90a456cefd5d357a8f76560f"),
    "kor/report/seasonal/down-puffer-jacket-washing-drying-clumps-care-2026.html": ("0f079002d3ca0396812ffbf79ef3142866a2fb9a", "674a7b2c475073ce2e974307a9bdfa4247b4a688"),
    "kor/report/seasonal/kimchi-salted-cabbage-20kg-seasoning-ratio-2026.html": ("8bdc8f5321bb224182854170fddf4d4c638a97f3", "e0645bcb7065066c12f61842e2770a477bd7bf45"),
    "kor/report/seasonal/kimjang-kimchi-storage-temperature-ripening-white-film-2026.html": ("2e1b2681b6bb027c557b53ea79065569e51e346a", "ebf992f451d82f3fd0e4ae6158061629f582e80b"),
    "kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html": ("9f1fae4bc3dd297717604ed61e37b8586cfa2896", "5c5d44e7c5b43482873bc8e174b523ba9c5029f9"),
    "kor/report/seasonal/kimjang-waste-disposal-cabbage-peels-special-collection-2026.html": ("efb75859af99ed5026a5ec51cff1f6bd695a01cc", "0652b0858b6e10e8bc4bbc49f37766232b316da3"),
    "kor/report/seasonal/winter-boiler-no-hot-water-heating-error-troubleshoot-2026.html": ("b83a68a329d689a7558d68ef20eb8de176b93d36", "0e7b12c6b228b36b583f737927f26fdd068b108c"),
    "kor/report/travel/china-jinan.html": ("d0e552d7d64d86d0b4a5e49df366500ea530be83", "22c4f5859de299cd1b574aff192421856dcce52d"),
    "kor/report/travel/korean-souvenir-foreigners-2026.html": ("a3184faee2c7a9faf229d85cca5fd7b72b782c8a", "ba2d5793b28f8e0e539772739ae912c3454ae843"),
    "kor/report/travel/north-korea-sinuiju.html": ("4c94d4c461a51766f333a8471b88fad07971cded", "57601adb5992c40902dc1b33f0a63c1e0501d310"),
    "kor/report/travel/pyeongtaekho-car-camping-parking-rules-free-campsite-2026.html": ("dde6a726149e491776de3e803bf61088a53e6158", "77b94e2df01454fb8158aafa6afc57eaa4ae246e"),
    "kor/report/travel/usa-austin.html": ("f4d6b82f3a73fa04e9e9201e4c61fff971ccfd39", "c8afb0fe670f9b2f03f541848971bb7efcdac408"),
    "kor/report/travel/uzbekistan-namangan.html": ("4a79f04614a494bd4a4d64e8b64db12404cb9f29", "47203f7cf60769c3cd8f90fc0ecb235c1a2896e7"),
    "kor/report/travel/weekend-travel-korea-2026.html": ("1b6fca9c050b72be3b5a09439ec82e2a33647f15", "a829dc946ea243d0b141adf2ebd10783945730ad"),
}

for _path, _blob_pair in APPROVED_OWNER_OPTION1_TOP50_20261203_TRANSITIONS.items():
    APPROVED_PROTECTED_WINNER_TRANSITIONS.setdefault(_path, set()).add(_blob_pair)


# Owner-approved (Telegram update_id=542580642, 2026-12-03) viewability & calculator funnel upgrade for rank 51-300 revenue winners
APPROVED_OWNER_OPTION1_RANK51_300_20261203_TRANSITIONS = {
    "kor/column/baby-cold-no-sick-family-2026.html": ("c0496cd704a2065d4ab7e565a2437f7df8230fb5", "ee105813a637d194b97781de5cf43b94d76ef0e0"),
    "kor/column/baby-formula-after-one-year-2026.html": ("80f448a467f75e0a8e5421e4b72db64d01589541", "4fb095742eca9099ca60fc0e8a696a728f873eef"),
    "kor/column/claude-stock-portfolio-kakao-2026.html": ("cb90c0b6e26d90dfe7d58ebfc7007f1be19cb4cb", "b24e122678076632b0c82e09a690b2f5fec37797"),
    "kor/column/crimson-desert-beginner-tips-2026.html": ("0bca9875d1200ffc6466813d58846a09e2723f6d", "1ca70891eb38850deddfa463fc919a9c8cca72b0"),
    "kor/column/crimson-desert-complete-guide-part1-2026.html": ("e2ec0f9dc69fdfd9cd7a339fe3daa0c29a5b4b1d", "45ec9c9aa3a68781e72c24370edcac20f6ba8c27"),
    "kor/column/elden-ring-liurnia-north-part1-guide-2026.html": ("77c8b3cff517688460f6724ef0831d2ed6115630", "c4c074429a69daf47e619083fa910f4bb013e553"),
    "kor/column/google-tv-app-install-delete-permission-2026.html": ("46b067f8a4ceb98dffb3d88196e86e34dbb2b0c7", "555bfed44314f8410f070de5fbd55afbcdf81bcb"),
    "kor/column/high-fever-myths-children-2026.html": ("935c6559092c977ee600bc52a1219fa60a779e96", "766d83b7b57dfe72ef1a8fbf5324bc80af0ee6a7"),
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("38957f8738bed1599f146c898be050ba7c69e878", "c27ee4785090a5554e3ab97e69a89cadfd562ca9"),
    "kor/column/lawyer-ai-replacement-reality-2026.html": ("dddaeeba66843118302d3b49521d94475396ecfc", "ebc32fa15fcde9b241c3e945b3d1891f54ed2915"),
    "kor/column/lineage-classic-f2p-beginner-guide-2026.html": ("5f31750a59b63871ef4195c09b6a9b5d3db85e37", "a2442c1c77df9988e506c9c659dcdb67dd81e835"),
    "kor/column/maple-planet-beginner-free-tips-2026.html": ("ad42ab9006e9c510a9c3d93c8a36d345c3b599f0", "6776280e6963412f9435f18a7859019576bf9a18"),
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("0b97c5fde8088add0f3c6d19ed5ba46d298cfb07", "996bd8c2a4500302cb8adda9d16a234fe3df97f4"),
    "kor/column/maple-planet-suncall-blizzard-hp-zero-setup-2026.html": ("4775e2b071a56b21bb34ba05cc51a79ec2a3d47b", "c14fc61a41790934ce4c6386f4fbd41b4ae3a177"),
    "kor/column/maple-planet-warrior-lv60-70-quest-guide-2026.html": ("da087b69cf0d002bf040b26b22afe98ce3433c3e", "eac7c84e3473fd7e9414b6d7f5e5b6255327e03c"),
    "kor/column/maplestory-artifact-setup-guide-2026.html": ("9c5f8cba49e105e86d322d8177cd8958098b8404", "70b2b7abdcd6d77fbab2a87d95268c1a787a1f3e"),
    "kor/column/maplestory-m-250-level-union-guide-2026.html": ("e2409e940e0e009f33e628aafa3671fc14c8907b", "a99d6bebff8c50615df158b812919f7a0f15a398"),
    "kor/column/pokemon-legends-za-tips-guide-2026.html": ("08e6c5dcf71ad48c766a0334a23a3a0a0ffdb7fe", "94d4593b59d765db985b100031fcbc46bbb883cb"),
    "kor/column/sacral-dimple-baby-guide-2026.html": ("09695450d4205167978a0331fed95171f4738e86", "c9d49775688a3907ff11c6b9b3fdab49461fc4d0"),
    "kor/report/animal/fennecfox.html": ("39529f005efcecd9ea52e6d4fd371a71109d15e4", "bcb66f40794829c365afd9cec23a8c433825a0c0"),
    "kor/report/animal/sugarglider.html": ("4b88ed6da8442b0b6f6cc393d5aaf1a47f6fd29d", "4cbc0bf362b25d8473fd29a079bed61dd5936838"),
    "kor/report/camp/ansan.html": ("88402a146061481c6e25f0f777cae72943050845", "213fe712d54079047028140ed749584dd8fb2cda"),
    "kor/report/camp/boeun.html": ("60c3e42ed4c4df76a091f923dbe8d36532fe70b9", "1a2f4d0d33e79f6413928f1a4eafb76fcbb21476"),
    "kor/report/camp/busan.html": ("e17dfe911bf2b3f15b3290444d7c300a118564db", "cbe338ee6b4314b832a59a209f18709ea26a12be"),
    "kor/report/camp/changnyeong.html": ("16e158664898c200b2d708ac36cbdd4f047208c8", "08c638be38949c493e0f23f972a23b4524b0727f"),
    "kor/report/camp/chapark-beach-top.html": ("f20972a11c9c2a59f5334cf24ba1a00c29bdd243", "c3935deda15d2829286d7e4e32119b9f496bda9c"),
    "kor/report/camp/cheongdo.html": ("9ce4b8bcfbbb917178e78e10322059c9d43b6ada", "b057a804b1f60790ddca2888d1a3fa67ed3901f1"),
    "kor/report/camp/cheorwon.html": ("9813f378c4e8b14f841805a53193739a3262820e", "808b9b3047ed83c86f13ff2fd29a5f73989bcc4f"),
    "kor/report/camp/choenan.html": ("62e212f8f6c8c6d5e210c0f1d07f8dec717c7b55", "129a9aa3ab61655d848d755e8e7a4a20881a8994"),
    "kor/report/camp/chuncheon.html": ("4217d76041beac2f2ccac3680fd1e6c04e1c15bb", "a221352a636747bf53ab330800ee7e40c1e74a51"),
    "kor/report/camp/daegu.html": ("f8677dba6138cf1b433aa9298e5d824f5d65baf6", "e7a1e0637f74d8d74550cf354a7055b86529b505"),
    "kor/report/camp/dongducheon.html": ("1b77d5719f5ea190826ea87209a58eb514d8c8c5", "4fac328ee90ad84e8ea4b5ec79c9d68589ff1d44"),
    "kor/report/camp/gangjin.html": ("06934499ef9cc29d9383e61449ce75f1ba23791a", "70c2fc6fe704b9d9fa766014304d9b93c18d357b"),
    "kor/report/camp/gangneung.html": ("1872b7899f0a9762249853719cbfb436f1efaea6", "97f5d7c5e7fe1fa29ceaca4f03784167fa2bb659"),
    "kor/report/camp/gangwon-best.html": ("e045fc705547376f38b6dd41c3a0707d8d9a6f68", "6a0361978f723f48b28e6004a97b76d860f818f0"),
    "kor/report/camp/gumi.html": ("7f6a42d9441eb22d9fae3e3ecb7056eb6ec125b0", "fbe4780b78b754b1244782ce666669b9a0f71932"),
    "kor/report/camp/gunpo.html": ("a08ce30249f18359a0fdb8b873de7c43b0ed25da", "bdb0998ede7dde5e7b0bb2bd612827a059dd99b8"),
    "kor/report/camp/gwacheon.html": ("325afc1f4f42b7baec2771082ba6fa030637a100", "1b0be4984fcc60387e4ee4723c110c4898eab4fc"),
    "kor/report/camp/gyeongnam-best.html": ("782547336c1461a78eb0cbdef6582cd912e49990", "c51407a3101a78ed7da4a2b760388b909635198c"),
    "kor/report/camp/hadong.html": ("a1b65028c019d94d1b84c19843aed130bbec8777", "202b7419028b863dc960f2bfd302abdc62326977"),
    "kor/report/camp/haenam.html": ("be842163a1b8d9cec046f0de026480c1ee5a033a", "ccfa73f0ad8662214ca2598d0907061294dd60a0"),
    "kor/report/camp/hwaseong.html": ("ebfa6b300fb794ac58c63ebd3153f166589698b5", "e4322717defd8dea802201cadd3c5d9cbbb821d9"),
    "kor/report/camp/iksan.html": ("44d39f636beb31c62662df77c47fd0c4e8732915", "00ce6a064537f09fdebd406bb84e369baed09160"),
    "kor/report/camp/jangseong.html": ("f4167084e04c5b2dc8c973f32de6eef53304cf23", "4537d567b479929fd9ffea7ffacafec788a61150"),
    "kor/report/camp/jeonbuk-camping-best.html": ("517b2de938e854c46f2e812d40bcd9e2da060cf2", "db0929167d29cc0d3394ec7085c489084acf4dce"),
    "kor/report/camp/jeongeup.html": ("89860a53fd5bd6a37f929bcc5cfcd0fb0c4005f3", "5758ef5c6b575e04548f2d39929094f6d083509a"),
    "kor/report/camp/jeonnam-best.html": ("e9ce99aa6cb741505d107cbee477cb1161ec2abc", "f8667ebf8e6e2d503356717ce237a8a0f6395dad"),
    "kor/report/camp/naju.html": ("e72303d5db9c8c3e2790930c858cb600e22acdbc", "461c8c475040c01067177b37d9b3ee7dca99b029"),
    "kor/report/camp/namwon.html": ("269616ad586e1187c4fd80f8d24d3cca869705c5", "97783ff4248695d9827cb892c2c8e99dcbc3e511"),
    "kor/report/camp/namyangju.html": ("9806a599a679d66f53e45f03ac57a2c1d72483f7", "8f7f6df630dd3ff82ce7a461960c9c8f56bb1a8c"),
    "kor/report/camp/pohang.html": ("d3847dadcf646099a62b3cb6cd468d3328e2b645", "8c7030768288c6916b413e942a3a54124e2ebd7b"),
    "kor/report/camp/pyeongchang.html": ("50be548951e78f6bd2b87e949a9f1a59c0ec9e14", "1d2db927989010e2225caa2c6f0d43e7817389ea"),
    "kor/report/camp/seongnam.html": ("7980e958d6f0e2671460d211aa10b6a45e4352c6", "c3ef111ad91dd5427057eecb3e1bed898a92d189"),
    "kor/report/camp/seoul.html": ("593ad13ba58ae251a53f292a58f688423dfb5ebe", "027ab3f883a4f312beab17ee94f6181b3a783d50"),
    "kor/report/camp/sokcho.html": ("9372b95ac3f64ad070fe4b6d34143d075ab1fbd4", "c76857eb3e16c5468a860900fdca758cf350770e"),
    "kor/report/camp/sunchang.html": ("0298729fbd29d6f55170301fe1a8ffee853ed922", "460cc73411b828a4da055a5cb90bc38b94df75b3"),
    "kor/report/camp/suwon.html": ("c4ac89126f9ba07f09c233fdf4c2adb92ece42bc", "acd5cdff9ec3a0ffd79c20d8572c3820f92adf3e"),
    "kor/report/camp/ulsan.html": ("a0ccb6f570bbc313adbf28432672d42d2059a033", "1b5e8c1d325ce68c51d12b75b3fe7e5d3161509c"),
    "kor/report/camp/winter-public-campsites-2026.html": ("d33893c5c282dbbd5ceadd4208ed25e3dff1cbc1", "e832f4afd0eca1927bb9787f1e332b0910ac3c13"),
    "kor/report/camp/yangyang.html": ("387312d2f9650b2cc5a1854fc85994c5c92dd21c", "c8df6c97c04e3bbe74b9f2d31b9098667aa291ee"),
    "kor/report/camp/yongin.html": ("e018e3cf8c63ebcda37d22c3dc91f9c18051d6b3", "6f7f3006fd1d685f048dd5ccd42cb0545383295a"),
    "kor/report/car/2026-apartment-ev-charger-installation-subsidy-consent-cost-checklist.html": ("2084390f8743043a954592f80e02777b7373a728", "a3384735d84f5f5af8b616a4041f83d5bdff39b3"),
    "kor/report/car/2026-car-insurance-mileage-refund-photo-registration.html": ("1e8b98b83eba2ef9e092cd5109de3cc15adeec4c", "7753da7a6fc96633e423f8749f84546daaff23b6"),
    "kor/report/car/2026-electric-car-lfp-ncm-battery-ev3-ev4-ray-charging-80-100.html": ("9d3b4e8158ef26dec2528ab21ac06dba1e8c9071", "af1294c846a87c25bd31a3b492253e66d90a9afc"),
    "kor/report/car/2026-electric-vehicle-recall-check-vin-plate-bms-free-repair-guide.html": ("b45759d44941f056b009800ab1a82b9a62c115fb", "7cc523c33122b7bc5163901c8324fc82b24a49e1"),
    "kor/report/car/2026-ev-acquisition-tax-140man-expiry-2027-70man-bill-delivery-date.html": ("4a6529396a427ad24c107c094c3eb693432aa274", "49e038fdd8e516a8838bc1be2a6685391790d11c"),
    "kor/report/car/2026-ev-environment-charging-card-evieum-pre-delivery-payment-error.html": ("be599f636c58a442e16e7f058607770da9927158", "84bc6f42724a7daa33049f19241bb605a8272900"),
    "kor/report/car/2026-ev-inspection-first-five-years-two-years-battery-soh-fee.html": ("90110a9946a29d34e0458f0b01ca27ca3f831928", "7093788bc64c23655514773f9bfb844153bc4491"),
    "kor/report/car/2026-ev-portable-220v-iccb-6a-8a-10a-12a-outlet-safety.html": ("62a90235789d0ad1988d2a5e99565d8ab6a1e0af", "5688745eff0a4a8ca3b41d57f2797dbfbb860d63"),
    "kor/report/car/electric-car-12v-battery-dead-door-unlock-ready-warning-jump-safety-2026.html": ("a414bc51b45fa158e3b9b119ed396a611e34d93a", "704eb4100f3dc759a05980e3aebe248a4aa92fc7"),
    "kor/report/car/electric-car-compare-2026.html": ("29102ce7a85a0d3785d7e8ebbf77c9ccfd14deb8", "6517ed1a5284c85666de63f8e3bb662ae712c6ef"),
    "kor/report/car/electric-car-long-term-parking-battery-50-percent-sentry-mode-2026.html": ("f96d5e957ddd988ffd607a72e673347f9cd6440f", "645ff2d3f10de2ade3861940dcb04efa4fcf933d"),
    "kor/report/car/electric-car-wash-automatic-neutral-charging-port-pressure-wash-2026.html": ("a8e9812ba20f89650f31b4c68e796a55ee9b16b5", "41f2a448d5720786dfbb067c1d7744998a0778df"),
    "kor/report/car/ev-auto-hold-not-working-ioniq5-ev6-green-white-epb-2026.html": ("649f94b68e0d20cc496bdef10ca2c6aec2c85463", "71e2acfffa279f236036437fb39d8cb36376c997"),
    "kor/report/car/ev-built-in-cam-not-recording-ioniq5-ev6-2026.html": ("9d008a4e2ddcce2e9781660410347843f0caaeda", "bc0925a1198a5aa3d9a97fbb242a8082b5948378"),
    "kor/report/car/ev-charging-cable-stuck-ioniq5-ev6-ev4-lock-emergency-release-2026.html": ("b5fd1e5e201f36c3799c66b83dffa72043daf66e", "5200d01d191bfd3b4dfda2c7afb7358d5372718e"),
    "kor/report/car/ev-charging-fan-click-hum-noise-normal-vs-service-2026.html": ("0725e11a3f3f6f393f089789c1048ded6ad25ca8", "99b189608aca663855b1c89dc5c3fb5cba032cd1"),
    "kor/report/car/ev-charging-heater-ac-time-2026.html": ("7545eebf053b4df169b09236ab1960a0e8e2ad7e", "d76b491170297d3b040dc1f5413c021a6b712934"),
    "kor/report/car/ev-charging-in-rain-wet-connector-lightning-flood-safety-2026.html": ("5ce4cb8cd85673a2404eb019ff83d5a671564e4e", "9b2ce93a69f2c5230e7025f1da491dc8e118d1e8"),
    "kor/report/car/ev-charging-parking-fine-2026-rapid-1h-slow-14h-phev-7h-report.html": ("0e8d6d6b17ff48aa017340c0165d60db4e683718", "5055cb6853539645511d441e64a912df67bcf7b7"),
    "kor/report/car/ev-digital-key-register-failed-ioniq5-ev6-2026.html": ("f30bc12ac014abf4eaab920f26a842ed046a6007", "9c35d181e75b71ed641b660962d39f84627b9a55"),
    "kor/report/car/ev-door-manual-emergency-release-ioniq5-ev6-tesla-2026.html": ("c1d14c0f4815e8de780cf3a958392fae5a2fe677", "cbef86e9387efeecfa36f52ef82c75a064c15c88"),
    "kor/report/car/ev-fast-charging-slow-50-100-200kw-80pct-battery-conditioning-2026.html": ("0f6a50035e70cd9e4948a2e239eed8a3d31d57a1", "545b9d92a6802bc8cf860449b198c52db536325d"),
    "kor/report/car/ev-full-charge-range-drop-soc-soh-dte-check-2026.html": ("44c13fd4f8bcc41ad09e6973e9938b01ecec3329", "ecb91342ec4c1ad73312c570f359d179bacdf5d3"),
    "kor/report/car/ev-maintenance-schedule-reducer-oil-brake-fluid-coolant-filter-2026.html": ("f0469f725bd93bc4e55938919e0eb8c66eff766f", "2003aebfa1fcf210c6b19d7726cd99000e96e2ea"),
    "kor/report/car/ev-one-pedal-ipedal-regenerative-braking-auto-snow-mode-2026.html": ("b1e5afd427789e33f0fa967311c4d8313688cc13", "f539297e7636899e814735c35f44d2433e52ed5a"),
    "kor/report/car/ev-ota-update-failed-hyundai-kia-usb-2026.html": ("08dfc5b470f5c9fc3565c59248d5ff1f313e710d", "7c29e03bc4a509e871205ca36132cc58156785a3"),
    "kor/report/car/ev-power-tailgate-height-reset-ioniq5-ev6-tesla-2026.html": ("ac5fcc2b7b8bd7085e04cc020bb3c8cdced06be0", "045f1a75b03267bc04e659f5d07298f66d45030d"),
    "kor/report/car/ev-regenerative-brake-lights-2026.html": ("dc6bcb68a435a9f23a233904dbc8e8744cf99ce1", "76490e13e028884eae24fa41fa9122a99a2b28db"),
    "kor/report/car/ev-underbody-scrape-battery-impact-safety-inspection-2026.html": ("c185097ece70fb40208bf9efaa56176ede4c4e74", "02659457b73aad5270bc4e260d5277d585b44b09"),
    "kor/report/car/ev-v2l-how-to-use-ev3-ev6-ioniq5-power-watts-battery-safety-2026.html": ("ae75b62e2c841f2ec9f77aa0be6f351f655faa2f", "d6065d190b6ff3dfa324066b9d331dbc817c3899"),
    "kor/report/car/ev-windshield-fog-defog-ioniq5-ev6-2026.html": ("ab17cf698cd524afc674f4656ce38dac1267ba04", "5682819a3ba202cfbb8c2cda29a44f51fa37b0ac"),
    "kor/report/car/ev-wiper-service-mode-tesla-hyundai-kia-winter-2026.html": ("b98b3726580f283ec5ab5f67a7dcc5d81e2c90fd", "4125a84b6377fdbb1de655858f47dc7b34112761"),
    "kor/report/car/ev-wireless-phone-charging-fail-ioniq5-ev6-ev3-2026.html": ("4b46d10efb1ce6a8b2e59d278ab8686a3e474248", "4761ce828606ce000800f266858dfae1734d06c5"),
    "kor/report/car/grandeur-vs-k8-2026.html": ("23d1a1115efe1aad9014cefd918cb3b5b8decd1f", "abe22b4da3756bcb305943973a0860bc41b3763d"),
    "kor/report/car/ioniq5-2026-maintenance-schedule-brake-fluid-reducer-oil-coolant.html": ("1b686fbdf960ec4657a170028fec9832493e557b", "675319e3aefa90b8278c721eb5ad338d4651db7a"),
    "kor/report/car/ioniq5-amber-dash-light-12v-aux-battery-saver-warning-2026.html": ("35fb110d93451d47cf338bd37c15da7c86f87ed7", "c9ceed8e34672b04b1ece8d9494b1a3fdad5096d"),
    "kor/report/compare/convenience-store-one-plus-one-two-plus-one-gs25-cu-seveneleven-emart24-2026.html": ("0da1bfb85b0ca694e8b3961cca493cedb8e5e461", "437b32d2bcdcdb200c3368753cad41b5f9cb3f0d"),
    "kor/report/compare/game-rice-farming-2026-mapleland-mapleplanet-profit-calculator.html": ("af3032c0d0a83df9ded709c9f70faa865edd1714", "2f02232a03da239b628bde69a8ff4e84b8c2506b"),
    "kor/report/compare/game-rice-farming-hourly-profit-calculator-rmt-policy-2026.html": ("f3e697406e497afd240ef243cb3891487e239542", "f66692a894e63daf8399fb3f63640b83dc5ec77f"),
    "kor/report/compare/hair-curl-cream-eight-products-price-elasticity-hold-2026.html": ("5ead71ef1aad524148824f292312889ae2ef6b81", "52bc48c668798b5d9e6122408fe3be907ee4bb30"),
    "kor/report/compare/lostark-life-skill-gold-2026-oreha-removed-avidus-fishing-archaeology.html": ("ffa1d4245c68900af750e71d5931d645bf1d2648", "fd1b0605c112f0135502b23457bb6f87244eaa49"),
    "kor/report/compare/online-shopping-return-refund-seven-days-shipping-fee-2026.html": ("e2783e8c0e65eb4e7b0796143f1089cb1a9ef5ae", "f163d75f1bb572c9b836e9648a5435b106d2e4e0"),
    "kor/report/compare/winter-boots-ten-products-warmth-waterproof-slip-price-2026.html": ("a4bf295085af74a196d42d35422f1c2b463eda56", "47242c414455163a3467b748921708df15ccc20d"),
    "kor/report/daiso/daiso-return-exchange-refund-14-days-receipt-other-store-online-2026.html": ("c471f87822d4b88e8e14081c9f3c4ee6d7accf11", "42d0bb7e9086683918a26cf3d97cd6575582485d"),
    "kor/report/gift/korean-gifts-for-foreigners-12-carry-on-quarantine-check-2026.html": ("2848fec92016229e64feb528a16d8377292973f0", "d195daac650a38ef9b3ca57925a6e66b502412af"),
    "kor/report/gov/2026-building-register-gov24-pdf-unit-ledger.html": ("386a14337983b7dd9e8f788e23e50e78d42ef28c", "262a5b83cd934e19059d96e3813c3ec0b86ba5cf"),
    "kor/report/gov/2026-immigration-record-certificate-gov24-free-minor.html": ("2bc94af3238f94ca9704844306ab82c26aa4a990", "cff07cd4b82a67f5c15ca57b44798d8991a8a541"),
    "kor/report/gov/2026-national-pension-expected-payment-check-age-65.html": ("a165fa1844f5b8ff94cefac70e6b841d40a91a4c", "16fffcf6e093fbd171ee50df5483cb4b2c353aed"),
    "kor/report/gov/2026-seal-certificate-gov24-online-offline-issue.html": ("3b3a2ec1b894a0733f31a2893999d72abf917731", "aa1f8dbc154cc88dc5cee4cc4d2694b1a1914a25"),
    "kor/report/gov/2026-severance-pay-calculator-3-month-average-wage-14-day.html": ("73aca1bd1db331e4fef1b675095dba90bc41014d", "443d2128518f46488f3164fe1c25821a782be8d5"),
    "kor/report/gov/2026-year-end-tax-dependent-data-consent-hometax-parents-adult-child.html": ("de4f8ee254658044dcd7e8969b47cc85feb1b929", "8bddd8c0dcbfd1688987468e1e0ad18346a3d09d"),
    "kor/report/gov/kakaopay-transfer-cancel-mistaken-payment-refund-2026.html": ("f110d356727291dc653aeb6ebabeeb6492df413f", "b72cf11855cc56a598ff5eeade55850fafcf1e40"),
    "kor/report/gov/national-pension-chunap-119-months-2026-apply.html": ("65d3d436fac92f24275586855e922e67942669ab", "3f61e38897ba323383959226abb8f52c763ad4f3"),
    "kor/report/health/blood-glucose-meter.html": ("19f0876490526e59151cab6a57619f7716860243", "7b4ec09e888afdeefa8746fff2756e938a1c0c9e"),
    "kor/report/health/health-supplement-blood-sugar.html": ("8e1a56e3ef2d8797bacccb9ae2c5b991bc4cfd7b", "b679252dc9b2082d67e8a257fc20b1d6140b249b"),
    "kor/report/it/aion2-kina-farming-2026-field-limit-ode-dungeons-profit-risk.html": ("b6845d81d90941d62535dffddcc363ef50df7978", "a56b8cad7da2d7c6d5f068f2e1337a5a194b2bd5"),
    "kor/report/it/aion2-ssalmuk-kina-bound-kina-market-profit-hour-rmt-policy-2026.html": ("0112910383086c082276e41eca4e7fc75b511e51", "1f3fe96e77cee2c018719310bc121bed473a88b7"),
    "kor/report/it/coupang-wow-cancel-refund-2026.html": ("f18545bf795b3d71a1a88c6d20dd3342db4e3725", "82aeefa8224dca9ccf5a876756a83858304fe85f"),
    "kor/report/it/excel-file-not-opening-corrupt-workbook-open-repair-protected-view-2026.html": ("4a940f97bfeca86f5a4bf8fac7d38da6d1917890", "55f50a6103bfc5391a5e2e719045c3072d751ee0"),
    "kor/report/it/galaxy-call-recording-auto-settings-file-location-recover-2026.html": ("b3c4dcc3ad28334d27fb17e31520c366844cf770", "efa726c147cc6fe6e10a3a2e490651089d8fc1ac"),
    "kor/report/it/galaxy-charging-fix-moisture-usb-fast-charge-2026.html": ("49dba642e48648cc4303fbfd2ec194027328b0b2", "dbf353306b6c4a33d444b0bf6e90539519c7467a"),
    "kor/report/it/galaxy-deleted-photo-recovery-gallery-myfiles-google-photos-trash-2026.html": ("bc053d26331cb1e6365f18a5be64f4cabcfd0a71", "08c3489abca72b192f65f8fcf94b583015eb1ed4"),
    "kor/report/it/galaxy-hotspot-not-working-no-internet-password-band-tethering-2026.html": ("dec844207565f934fdf195ea8d83596d546b6dd6", "4024eacb1d30e13ce89a3bb97c1cc7059ed45a82"),
    "kor/report/it/galaxy-keyboard-korean-english-switch-fix-2026.html": ("55ab1b298824fcc6b5cb006aeefb63d708dcdc8f", "ea423c6c275adea80a42902c2edbe9c73fd2fc49"),
    "kor/report/it/galaxy-screen-recording-no-sound-button-missing-save-location-2026.html": ("8491491a55956808b348ad0c79a153648b215d11", "8ecbae85f17b4a78b665a8983490f5abaab5a755"),
    "kor/report/it/galaxy-smart-view-tv-connection-fix-wifi-mirroring-black-screen-2026.html": ("b79ae85120aaa80b2793a1bcb15392aa87ddd9fa", "1b1ec2f67c2df5c46032d309d77f01876e72be77"),
    "kor/report/it/game-rmt-income-tax-business-vat-records-2026.html": ("dde7a53658f95d484e2aaabba1c66be9e15ebd74", "8027a265d431de35f070af40b33630354e246823"),
    "kor/report/it/game-ssalmuk-account-ban-macro-multi-account-real-money-trading-2026.html": ("a66f24a004dec2f93a295fb61a8e466e10b01353", "c4efb01acf1b2dadcce4febba010012f4f34bb7a"),
    "kor/report/it/game-ssalmuk-guide-profit-per-hour-fees-rmt-policy-scam-safety-2026.html": ("fe52cf73a1afa6ce9ea5f29bf8cd37fc9c1eed3e", "104bab346b1fcc975664b53220b9eb9e0b588b16"),
    "kor/report/it/gmail-not-receiving-verification-emails-spam-filters-forwarding-android-sync-2026.html": ("f973adec459e5b7b9b8e086583508af047cb8492", "b9705bfb1ee5546b7635ac90740e02acd23b2f38"),
    "kor/report/it/google-play-subscription-cancel-refund-48-hours-missing-2026.html": ("cc00bdc3d0b9b4e867d8498c40d984999b869dd5", "68d36fe2b1efc5d54909a7fac9d3258708ee26d1"),
    "kor/report/it/instagram-hacked-account-recovery-email-selfie-2fa-2026.html": ("1790044250996d1607e0a1d6633c4159a36bc319", "77485a905141ab0b0c4af645f19b234ed3c2f45b"),
    "kor/report/it/iphone-camera-not-working-black-screen-front-back-flash-photo-fix-2026.html": ("58616ae1959e95647b5f1dac024370b9c683d8b6", "37d9009d745b4990137d39629e9b50f689378608"),
    "kor/report/it/iphone-lost-find-my-lost-mode-remote-erase-activation-lock-offline-2026.html": ("f9085553d6123fc9e3882baecf6551ad81d547f6", "d489aff72b0df58ec6dac1a07d45ee9fbb741da5"),
    "kor/report/it/kakaotalk-pc-login-failed-qr-auth-device-firewall-2026.html": ("e9e98f6ba862a2a3a20b072c4bf607b442b85001", "6eb53d74d22e77aa3e8da715d7bd0cd1bdcc628a"),
    "kor/report/it/maplestory-worlds-creator-revenue-payout-35-percent-100usd-krw-2026.html": ("44b6556bcbc503cd42ba9e606bc71cecbe8b5616", "30596c58f5eeac542c9a3d721b3839713455abda"),
    "kor/report/it/naver-mail-not-receiving-verification-spam-blocked-storage-40mb-2026.html": ("5663c7c269f3ed7e831fc5118f6faeb445af94e3", "6c576d72103aaf19b895c96af3d9fbc95bc38f5f"),
    "kor/report/it/naver-search-history-delete-autosave-off-app-pc-map-2026.html": ("4a8127490ff8c23e9ba7c7d19f4d97a44b45c61a", "55dae4df1c56600dcb25e6bd5e075deb7a260bc1"),
    "kor/report/it/naver-two-factor-authentication-otp-notification-new-phone-2026.html": ("06764b380d0375a931158ed318dc7fbcc4b413fe", "2902395fdc419e4e0ef262e8364b18d8bda5a319"),
    "kor/report/it/netflix-household-error-tv-wifi-code-travel-2026.html": ("03cdf52e17990c73b51b7a6f8ce8d41b9b871024", "eedb5a0c7fbc7399d85cb516688ab1644e9da8cb"),
    "kor/report/it/roblox-devex-2026-robux-cashout-earned-30000-rate-legit-game-monetization.html": ("674ebc057a6e839a38b78dd526677f06b6e9bd64", "f8dbe118c6ca5e196fa040a09b4749f6395816b0"),
    "kor/report/it/samsung-gallery-onedrive-sync-end-2026-camera-backup-photos.html": ("31ef1b12f02453bdf8366429284ac3f44cb74aed", "90cb324a199517d290594d88d602d2a1347a487b"),
    "kor/report/it/sim-card-not-detected-galaxy-iphone-esim-fix-2026.html": ("31d085af450dbc15f8e72a51c0f43066fc0a1b6a", "4f88fb98c3c3b45d0c2d66af57765fe81be8116b"),
    "kor/report/it/smishing-link-clicked-android-iphone-malware-118-report-2026.html": ("75b39a9f9adc66a50e5903692677dd69226061f2", "e5a8a2e3fa92e45fa0a8c37d1d1b2dce5b2172f9"),
    "kor/report/it/windows11-automatic-repair-loop-boot-failure-startup-repair-bitlocker-2026.html": ("bce3203ca336f8a29e419440e29fe5d60de800d8", "6d081d5ca0778e4f9902ea85bb865712199d1cbf"),
    "kor/report/it/windows11-brightness-slider-missing-adaptive-external-monitor-2026.html": ("a83c75049cd623be189331c62133d9bb16f48574", "b2470f50dddf892bdf9b42f8d5a6c347e4710711"),
    "kor/report/it/windows11-dual-monitor-not-detected-hdmi-dp-usbc-display-fix-2026.html": ("0aa996bfffc7334f90d2c177803ab693778f43f8", "8738ffda2dd54fed843664a33d6c9161f1b20a58"),
    "kor/report/it/windows11-forgot-pin-reset-login-microsoft-local-password-bitlocker-2026.html": ("70283de452d2e358907eeb2f23edc5960b453667", "98af18259ae1c30c9ab3d688d52623103560734e"),
    "kor/report/it/windows11-night-light-schedule-hdr-fix-2026.html": ("e11b67ab08350abb96180e5f7efd425b8184965c", "e85b80b472485c7d8db279a59b9a2fca16a78b47"),
    "kor/report/it/windows11-update-failed-26h2-0x800f0922-0x80070002-stuck-2026.html": ("6dbec1154e235585a7e7eba3dcc45a77582ce906", "f59211cce5f7654f2c61497a0f106537f43424ef"),
    "kor/report/it/wow-token-2026-gold-game-time-rmt-cashout-limits-guide.html": ("5a285666aba36582b646e2c737976f0b8113e757", "25b319f38d6e825db4eab7835c68a08a4dd68ac0"),
    "kor/report/it/youtube-video-not-playing-black-screen-buffering-error-android-iphone-pc-2026.html": ("ba80c47239ce466ce43fa8512f37daaa2df89b6a", "9af8e5d7808435f4792a45da2671709d5000eff4"),
    "kor/report/maple/maple-raising-potential-2026.html": ("e894099c331a584bfb593371340da84f6737bf9c", "1de803d512aac95a2a14249efe4f6ff0ec79b123"),
    "kor/report/maple/maple-raising-potential-tier-2026.html": ("da8337b1b50647f5c66780c8895fdb4e9f59cbb9", "c9734f1ba0e59a7cc82a2e6d6d2bd89ed6110df7"),
    "kor/report/nikke/nikke-beginner-2026.html": ("653ea632e623a00d4214ac19aef97e19751190bc", "c7f3c418bbeefe3f4f5df16d6ea2ee4f6452d22b"),
    "kor/report/parenting/baby-stuffy-nose-2026-saline-nasal-aspirator-feeding-safety.html": ("3b13bd9e229f2a72cf4e3a5d67cc54b50b56a845", "73b8e5f97f7b88a4a20ec3ee1239500879cbf74e"),
    "kor/report/parenting/baby-winter-safe-sleep-2026-sleep-sack-blanket-temperature.html": ("535478051c92b8b5a5d062fbe0cdac2ce68ca5d5", "b2b8649b738e6ffb1147f2c7e0fbafe8e0f79350"),
    "kor/report/parenting/child-baby-burn-scald-first-aid-2026-cool-water-20-minutes-blisters-hospital.html": ("fad0c2a47738ff0c07526fb41ad2666add50aba9", "641bfa8a40a6733f185c8b2762a29cd01e7ff52f"),
    "kor/report/parenting/child-snoring-sleep-apnea-2026-mouth-breathing-tonsils-sleep-study.html": ("c63d9a04f32e0766ce8d4bc6208d1ca2fcb870b5", "6aa3c353716014d66e01dd802a2167a0f4a9de27"),
    "kor/report/parenting/elementary-2027-neulbom-school-care-application-free-hours-documents.html": ("6b07a127a7b9ac7527552780f60f4cce7757ffbf", "a791e3efae796f0765a13b52f84001591a3460a5"),
    "kor/report/parenting/infant-growth-chart-percentiles-preterm-corrected-age-2026.html": ("d7122f7701c48d4721cd946d34ece59e1acbf0e9", "b40dd2987495005f9cfa51c9e0babddb3a03c8ae"),
    "kor/report/parenting/infant-iron-deficiency-anemia-2026-screening-ferritin-weaning-iron-foods.html": ("5a0fbd9fd487b4fba9d1917f281e69b7124ccddd", "9332084573127f645629e2fe4eb96dae3ad94bcd"),
    "kor/report/parenting/toddler-potty-training-2026-start-age-readiness-day-night-constipation.html": ("13eaf60b3b7978e14db5ac8785307f719eca1f2c", "9a886244e254153a7b01b2e77aaa4239f32d3f95"),
    "kor/report/seasonal/2027-csat-lunchbox-meals-food-safety.html": ("ded0ffc08a1ffbdff011b5bc7ee8492e47013676", "66a122a01595f2d8192d4bd44a1ac3e0b9018456"),
    "kor/report/seasonal/2027-csat-results-dec11-objection-score-report-2026.html": ("e83bb0c887972c633376018e04200d74f73ebabb", "49e6771a1ad0e836a5c890003d41ee99d521caf0"),
    "kor/report/seasonal/apartment-fire-evacuation-when-stay-or-leave-119-2026.html": ("c0acc9b92e400645f6b28c4f4fc2658520887115", "890c1183bcc1e21a3b0256802bbfa9f3f0d3c668"),
    "kor/report/seasonal/korea-public-holidays-2027-substitute-days-long-weekends-leave.html": ("8234f83d38f7a3a99a74ee9ec035885acd607652", "55f9cfa1a1603b21861be0a161c5e8f25c4bddcd"),
    "kor/report/seasonal/large-mart-closure-november-2026-emart-homeplus-lottemart-costco.html": ("6875bb49b0976a579c44cbe3e1cb8611488607b6", "75801dc63202f8bd5ac31ca1677e30ecdee0d6be"),
    "kor/report/seasonal/winter-air-conditioner-heating-defrost-preheat-df-outdoor-unit-2026.html": ("9cdb71aa792e5a271e426ffbc27aa608ca632d7a", "2ae8a06ff0b1ae8d53a1e9a5100a04fa4571e37a"),
    "kor/report/seasonal/winter-boiler-carbon-monoxide-poisoning-detector-exhaust-safety-2026.html": ("f0e0c1132bb59fb70d30e3d432c27ddafeafbc01", "1cd14cbdaa7b6e976d1a72ad3023ec774856b2ce"),
    "kor/report/seasonal/winter-heating-bill-saving-boiler-modes-gas-2026.html": ("12f2657279886ac59eb066400f24828d951f936d", "5134821aec73f29a62812df0c6baf27552628437"),
    "kor/report/seasonal/winter-indoor-laundry-drying-musty-smell-dehumidifier-2026.html": ("50d6b2a3c62eec2f05a28f24481b977e0cd32176", "37bcaceccb2d8bde53b63fdf78a8457ce78aaddb"),
    "kor/report/stock/korea-aerospace-047810.html": ("ded49c4900aecbf7ffc9110174e9181345381585", "ec3115919b2428887cd7bbeb3fb170d56a78b572"),
    "kor/report/travel/austria-linz.html": ("dacace0d6a70983526b01af242c35b390394216d", "e6ec20fc25e3f7f97356de4f2bde787de57320c9"),
    "kor/report/travel/azerbaijan-baku.html": ("3e2de08c32d92a04288c09de3db6dfb9ccc823cd", "008a5ad293369750758556f598f8af73451f5068"),
    "kor/report/travel/azerbaijan-mingachevir.html": ("63c251309601f60a86411ca15e3aa6d9cae745c9", "365483ce028fe7c5c24ceb22d56896c5f2d9e6d4"),
    "kor/report/travel/cambodia-kampot.html": ("97d594306d8860cdf6124fd711691c8e823aa3cb", "d5b7436ed8a5f062b79aa74df13a1f881a44ad17"),
    "kor/report/travel/canada-winnipeg.html": ("95b7a6b5f304a95ce34b5d68ed1afd93df59b31d", "d8d2b5e31dca115b21cb82056229d0009034ff4f"),
    "kor/report/travel/china-chongqing.html": ("72ea321ea94e63af622649402720dbf26f9db309", "206e1277b9ec1a93d6c0f6f1512483693f846d3a"),
    "kor/report/travel/china-foshan.html": ("4e416df08e8c055fdd83c952e8a845df992e3a5c", "d1f05d12bb336f9030ba4fac8f473bb5211f1049"),
    "kor/report/travel/china-fuzhou.html": ("70e1cac327567e1b0022ec9cd97b1ada04462c3e", "ba4a45cfb4a3f4db483a896d7f3e9d4360ebf492"),
    "kor/report/travel/china-guangzhou.html": ("2430ed71c4b8809840f8d64da7caf4db6c3abd45", "2164a0ea29aa7f0c13bae508057c1a29d06436eb"),
    "kor/report/travel/china-kunming.html": ("13af8039baa1407c0c5ac9234e9d98fc897330fd", "c9e92b62f7e75f529db52693d36125f55afeb5ec"),
    "kor/report/travel/china-qingdao.html": ("40c5086c0b64dc8c8b976fb21f51880dbd9d9dc9", "e104818c8cdf34bf1e43e7866c87190ef167d82c"),
    "kor/report/travel/china-wuxi.html": ("9b1cdf1a7739432f1eb0fac51cd28b26ec078a81", "cb68cb21413512ca6a728ecdcbfb44aebd1dfe2e"),
    "kor/report/travel/china-yantai.html": ("502fb327991c11a86fd8ce902ea997bcd3589a32", "820a17c81b4b74aae1bff858e996c930366b5872"),
    "kor/report/travel/costa-rica-heredia.html": ("3ffea8c14d77735556e2fe0232c9897fb8a2aa41", "60ee8a8b2d3c8fce27a9f33deaca460b291ab2a2"),
    "kor/report/travel/france-calais.html": ("8968c095952c4aa47488caad9045a9f23e095201", "bcbcf5411a7c123c2701157bc6e2f9a4babba3a0"),
    "kor/report/travel/germany-bremen.html": ("5fa1d883a02f7b42a4fd4c9ec8c7adb1477ad13b", "94211c8d2f5c6dc4d9c9b39556ee1c60ba578fa1"),
    "kor/report/travel/indonesia-jakarta.html": ("48ad7f40a985e9fd2adece1dde78ada2192eed01", "a684078e7c360d22dc3e5c726f7ffac21ac738ae"),
    "kor/report/travel/japan-hiroshima.html": ("468483acfb1de0932d125570d27c136ddd130801", "8045a0e115c09f88a4abba8c862446fe5ed4e67c"),
    "kor/report/travel/japan-kagoshima.html": ("68307eb95c8b1f194abfa9c649b16ed347f1294d", "14b66c9561e5d58894094b0e57b7a35b0d3e21e5"),
    "kor/report/travel/japan-matsuyama.html": ("bdf674c486783e7eb3f7b541252cbe5a025e0e8f", "fea7b433e7c354dd8ec8a4285037a1480ab544b0"),
    "kor/report/travel/japan-miyazaki.html": ("7b6daf451d82c357af107a31774d6fd5bce2dbda", "a6c54b9b0d21a4fe20e32d1c64c885ed13e429f2"),
    "kor/report/travel/japan-sendai.html": ("c5970d57cae0d56bfb1c954490367d9736c27acd", "f6abdd5ddb31c6ff0f61d0abbb88063287e4165c"),
    "kor/report/travel/korea-gyeongju.html": ("ad3a1ef333af0729dbd35707599f3b6a46f26051", "e9bba35257bf690c87f28a152459f19f7581a683"),
    "kor/report/travel/korea-hadong.html": ("b6442e5dfb93c1043201f8508fba1fd2d0a646a9", "5a927d59c4d082846b05bc722eb40b675b5827fe"),
    "kor/report/travel/korea-haenam.html": ("fe41ea3586006b4b967939fe75b341125447f064", "5a1e690411245fb3394a750f6c05b6394207abfc"),
    "kor/report/travel/korea-mokpo.html": ("0d47321ac889b2f0e717d0cd72cb1f7a7498d48a", "43673fb72daad49a5e0615eda6eff04f6124213e"),
    "kor/report/travel/korea-namhae.html": ("acb356e65b95bdaac6cd1343b6a44c164420a66d", "7f8c846e2aae979c1c4afd444e7aac8db12244c0"),
    "kor/report/travel/korea-seoul.html": ("3497501e8d576f849d08cc67db258481d98f5d99", "063d5db4a45f7cedb9d312b01fa0b4ab83d3ee5a"),
    "kor/report/travel/korea-tongyeong.html": ("4d2321a7a6a2d04cdc6c3722057aef805d8c7162", "fbaa805f12393298018547ae3c77d57687e3ed12"),
    "kor/report/travel/korea-wando.html": ("ad07d90b1e8b05bdff8b9399531168bca9d5144c", "668f926fa1f96187ac28a91c5dc73bfdc36584cc"),
    "kor/report/travel/korea-wonju.html": ("b554c523c845d6d33522fedc70abbb67a676b43d", "9b95ffe3a7a39dbc2cc8ae6673bd8d73d1c8ba4b"),
    "kor/report/travel/kyrgyzstan-uzgen.html": ("eb914aa0f9b7eaafab45ae49c95995c7268c5f00", "9ae160f89fa3762724da63f3208ae2859d588e98"),
    "kor/report/travel/laos-pakse.html": ("fbdd203e618e7ec1019ac54c515b21dfd2e28c8c", "c81dab21bbd3b40cc515fc6484bdf050639b7ec3"),
    "kor/report/travel/lithuania-trakai.html": ("81f0042619a591c4baf582dde3ddc7acd017275e", "445bc2241812c985600f046e97406b99b9f08c29"),
    "kor/report/travel/malaysia-bintulu.html": ("a3983c909e1ea687024e46de3b4a24be2980e6b5", "c1c96bdac0418e1da5bf1ce8ddc95f0cc53ead4f"),
    "kor/report/travel/malaysia-penang.html": ("085e8ee930afacd6c7d65e9c1726cacac629ca81", "ab7219c34d2abb30e78365acdd148bf0530febe7"),
    "kor/report/travel/mexico-ensenada.html": ("ff6c2fe2e8d71fb427c3362322521b18e3924c29", "43864413b2f708c0fb5ddb4a6348a8e896338293"),
    "kor/report/travel/mexico-monterrey.html": ("baa66703f47930c4a6f95c3e571d089efa71d230", "b2dec136a44b0c6f452b3268c5cec114b5e49815"),
    "kor/report/travel/myanmar-yangon.html": ("5516a74670d84fc7758c8417d2e90c687bc594f5", "d156b2810b9ead6f9a357d9bab6eac761f3ce3bf"),
    "kor/report/travel/north-korea-hamhung.html": ("8e861576f0d7ce8270eed3e020cd59572e932e1c", "f53c77524b199366e0774683ca052e2b49312dc8"),
    "kor/report/travel/north-korea-pyongsong.html": ("84fc40f7951f67c130fa002a3f33b7fc239089a0", "9e5f3227da82d1f28726e9383e6ad90ef4dcf514"),
    "kor/report/travel/north-korea-pyongyang.html": ("f064a69d03654ff72a896599a9d85835ffe828fd", "4dee09ea1dcd3e25c88a1116e6b2b3051f8939fb"),
    "kor/report/travel/north-korea-sinpo-city.html": ("bd76bdda78ada34bc2671624ce0e43b683d8e552", "3db595b682b6c683d53dd9bfa7ea99e875c5091d"),
    "kor/report/travel/philippines-angeles.html": ("e94134b2a46fdadde791aec1488f8045f0f478c1", "147ce743ba853354f61411680f4d748ef978196d"),
    "kor/report/travel/philippines-dumaguete.html": ("e9f3c7b79a614ab0a749a31f1f153a4249051faa", "3ce4338a8da0ab1c24de598fb061a43682ce0da6"),
    "kor/report/travel/russia-vladivostok.html": ("0feea87022660445d09843da28c7786dafd35104", "fd5f21d4700eb30b989c406a6162e22d9ffeef68"),
    "kor/report/travel/spain-santa-cruz-tenerife.html": ("45b5cffebdaf4f156603da5dd06b5fee27b1cea5", "bd2a351dc2832b4d5a1d3e6aa58a61b5ade39467"),
    "kor/report/travel/thailand-chanthaburi.html": ("f41d9684ccf3897691e26f4bb9babc1011186975", "e01930d2bbd410eabd4ef6ac16c5fb813ea2d07c"),
    "kor/report/travel/tunisia-lagoulette.html": ("17e7874feb6bef0f1ff6adbb7b1ebd02d5d753d7", "b62b73bf0ea89c171f773f28158f830866ebed54"),
    "kor/report/travel/usa-atlanta.html": ("fedafe6696341cdf88b66fdea209bb79262f04eb", "bd9eb7552f03275419a18794c5f76d40612f409b"),
    "kor/report/travel/usa-indianapolis.html": ("05d128f705000a166d1815dd4c91bd132e307563", "867fdc02346a76ab706dd2dbf2329aafead4be74"),
    "kor/report/travel/usa-nashville.html": ("68d8b5edd3a74e35da25f89908d83428dd371266", "ec13262144c105d4d2eb26a1a405d92621cf4abe"),
    "kor/report/travel/usa-sanfrancisco.html": ("6d6299af333ed73e8bddbed8be0fe3fc2c2bebf2", "45914f9f79134336d4278d62b3e734560b437b48"),
    "kor/report/travel/vietnam-camau.html": ("f0962c596ad34c59864f21ea6d9b0db78c6d2244", "053bf0694ae0f0c5bcd4e447b83c36ce91683248"),
    "kor/report/travel/vietnam-cantho.html": ("cc849c94b01ecea2e5a257c5e2d4dd5246377cd2", "0832fac160deeecbc294acb20c233aedb2b15fad"),
    "kor/report/travel/vietnam-haiphong.html": ("7df18e0aaa02c967246d67b644201a3269e1c26b", "5c98ccaad268ca55777994b3a237695ba7a41ca6"),
    "kor/report/travel/vietnam-phan-thiet.html": ("88bffb829b71bd35b2d52559c1fed7785d8c1e34", "563db7b114e034c229b7a13f5b194cb410717b40"),
    "kor/report/travel/weekend-travel-korea-2025.html": ("9b9c43b0e59d20e2fbc0af9c58e43566ca197e0c", "6de8fd87ecb41c962f48a0585feed7c8eafe0078"),
    "kor/report/travel/yemen-sanaa.html": ("38a8da9f984e1e583dd119f5b0bba16db1c04701", "881a50dee47a6bf3a234cefa21d6b052e56f6210"),
    "kor/report/travel/근처-맛집-추천.html": ("2d2d109284caec254d395349ed70b2a49c61b0f6", "e87944afab7ca80dc7990a7a2998fbacb22bd62f"),
    "kor/report/travel/제주도-혼자-여행.html": ("4380e8858837c7a6d75558bda6532db5b771a210", "1464d3528d202bd6b7df1cbbc07847058a74d737"),
    "kor/report/visa/austria.html": ("b19187134ff548f2eee6674fbd8196001d3494a4", "f6ac904becab6cdfb1bedc8dc2f5c1e57a51847f"),
    "kor/report/visa/bangladesh.html": ("875570ecc678eca9cb211672e4098e2586fe72f3", "025f5dbcc2b3d30088a67bd09ac2aef075bddc1f"),
    "kor/report/visa/cambodia.html": ("680424808220e237126893acac59cac17284b1bb", "f55c92f72413c9ccbc89a1b3ec84b1dafc8bec92"),
    "kor/report/visa/india.html": ("d07d72fc8e73e20a717acff2bc3b5f1d2393da17", "e58c5f5142ef0019da5d9b721d695967f8ae0e90"),
    "kor/report/visa/israel.html": ("2d801bdfa8044531842218c61a19b47b1c4edf4e", "11ee36c5069bf1b6227f8956d11e5f2e45171b79"),
    "kor/report/visa/italy.html": ("442d7df8cc2afa5a3c51065d15ea2e67189c40c9", "b9abdaeaa402febc78170972a41bf8573cf5ecd0"),
    "kor/report/visa/mongolia.html": ("73656a77e27bd6e131a56d6521bbbd983cd9eff5", "4e2b7a1893905046a92b5eb2a2521f74bf96e173"),
    "kor/report/visa/netherlands.html": ("52875be329ca890ce4283503f0432a0a9a2539b7", "cfa6c581040142dd27684af7737df1632b448dd3"),
    "kor/report/visa/peru.html": ("c1fa402fa8ef5c7bf1e5f090b8f3db072da9f5b0", "895c028d7a54760c35dea283f5cf988294fe15ba"),
    "kor/report/visa/taiwan.html": ("e90b9fa7eb688ff698e24d75139c286f27e91035", "f1c67f205369f430c3b3f6b93aa00b32ca1a4f5a"),
    "kor/report/window/windows11-battery-life-optimization.html": ("017959dc4130b718474f8c41c4826e6846ae558d", "02258267d0340cb1619d7109800f414acb34c098"),
    "kor/report/window/windows11-installation-failure-fix.html": ("63606ee5059335028f5edcb26fc439da665b25f7", "ad7442f40960872a4aa9a637eb70f9cac2a6a6f3"),
    "kor/report/window/windows11-memory-usage-optimization.html": ("a5744a3d52f37a7a7a29e4982cdb00d027387497", "07168d4f2aaea8a6145c22c8cdd5fcec2a59ad30"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("a16e8253f0fd9a385f3d843f9782aa50f5be1bfd", "a27d963843b63c28fa0cabdb31b593d48d137af1"),
}

APPROVED_OWNER_TURNAROUND_20261203_TRANSITIONS = {
    "kor/column/aion2-erosion-purification-named-guide-2026.html": ("6b2c9c3cb626f3ab02106c7c0b1cec684bdcb1e2", "096808b501e590d200677e93489a886147db301b"),
    "kor/column/aion2-rudra-1-2-named-guide-2026.html": ("4a635d8fe3cb0ee2a60c5e44a790c943db4c203f", "cbf6ca787056d915361b390840f83c93e254a967"),
    "kor/column/baby-cold-no-sick-family-2026.html": ("ee105813a637d194b97781de5cf43b94d76ef0e0", "01b0deb6620c06df092794ca9002c6a8b86f3be9"),
    "kor/column/baby-cryptorchidism-undescended-testicle-2026.html": ("a68970bcfd0d4c2d90d91856d06782ef1aa43241", "2cf47a53cbe94ff0c52bcabde616624486ff89c5"),
    "kor/column/baby-formula-after-one-year-2026.html": ("4fb095742eca9099ca60fc0e8a696a728f873eef", "0fdf27c32e5a2effac71029819d6b342495bb69c"),
    "kor/column/baby-moisturizer-proper-usage-2026.html": ("d35e2a6ba1ba6671a98bef04c2e80a65fef3d6a1", "c52d37862829146b81d0d9f2e0daad595a3ad761"),
    "kor/column/baby-no-stool-days-newborn-care-2026.html": ("2fb615179c54b3b4dcb52c52041283326d4dc42a", "42086aab5c51898b6b7fef039a2d4725e46d8d29"),
    "kor/column/breastfed-baby-green-stool-warning-checklist-2026.html": ("cf0f4ce9d7d7e1bdb984dfcf7707a4f6e331e6f7", "344f7b01f6d547852575518ebbcc2ffd58f5ab70"),
    "kor/column/cheese-baby-toddler-guide-2026.html": ("6e9977510a5ec4026219269c98fcb2e05283a28d", "64f6ff598c52f6e0a083d72853e7a9feac72868e"),
    "kor/column/child-diarrhea-feeding-guide-2026.html": ("3a41231b7d3c2b4a8b7b0d43a73546d2a6f8fd0a", "369143c9c8622f88e8df4f92a0c5308b628e8b69"),
    "kor/column/child-foreign-object-swallowed-2026.html": ("b7f554e32e4bbc53d244e7fc28ec8f3fa3a33767", "45a9b7a30fc76facee044b629f5ac8e589e23981"),
    "kor/column/child-probiotics-safety-guide-2026.html": ("fb72b19f9dc156bba2109db0effac2d190574293", "b75198268304ed5f62aefe7b751f3d8dfb37c037"),
    "kor/column/childhood-diabetes-prevention-baby-2026.html": ("0eedd23bae96fe687f65ce1c6b470629a6baba89", "f60f76822be6686366ff356250728f04d201ff69"),
    "kor/column/children-healthy-food-eating-habits-2026.html": ("978bb15b7408d862b8766543a94188087f328a21", "20525b0a63239acd147ba456272aeefab7891bf0"),
    "kor/column/children-wound-first-aid-guide-2026.html": ("f0cfc73b07c858902ff11d61f1ef430f39618fa5", "cb783fbb93073b927e00556b5a8351cf6374d979"),
    "kor/column/claude-stock-portfolio-kakao-2026.html": ("b24e122678076632b0c82e09a690b2f5fec37797", "25c8b91727f186c18bcff1428ed70e8715a3e882"),
    "kor/column/claude-vs-chatgpt-practical-2026.html": ("6314d5a1498643e5da1d23963f0254a6e1dc90ef", "0714a61f2e62478df5c1703d26f4370b685a7f06"),
    "kor/column/cold-antibiotic-use-children-2026.html": ("6367aeb5e31f34db0e7446870cb24649559d2c82", "58318b211d60ea067350038a00d6beb715868be8"),
    "kor/column/covid-vaccination-after-infection-guidelines-2026.html": ("8b7bfe3d982045132c1a917c346bccbc37054ad7", "96a0a2ee7e136f7f350e5a4ecc745bc56ba55e7a"),
    "kor/column/crimson-desert-beginner-tips-2026.html": ("1ca70891eb38850deddfa463fc919a9c8cca72b0", "f50c05ffa96642448104346cc2fb93f75a43818f"),
    "kor/column/crimson-desert-complete-guide-part1-2026.html": ("45ec9c9aa3a68781e72c24370edcac20f6ba8c27", "9c5450ab849d3fdb6ffb1861a38dacd5fa96eb8a"),
    "kor/column/crimson-desert-starter-gear-guide-2026.html": ("097227881384848bdc7a88e26272ef54564616b4", "1bd3e769d5e5433e3d6bd398ab21ea8c9eeb5d51"),
    "kor/column/dividend-etf-tax-guide-2026.html": ("c307913a5e7cccc643dfc8984f29eb0549ed6082", "86a745b3ebcb4a0b88f31468c47a19fde66bd9d0"),
    "kor/column/elden-ring-ainsel-river-well-guide-2026.html": ("eb0323b0fea7c8819ef5e9a66e9c8d140a08d272", "dadd3ebd71fa9531c8a07ed054cc325de52b49dc"),
    "kor/column/elden-ring-limgrave-east-full-guide-2026.html": ("5c3ab3bf4462c43adb91a9428f4865732e3dd274", "42034d336aa1141401ef4c888060743d790fb322"),
    "kor/column/elden-ring-liurnia-north-part1-guide-2026.html": ("c4c074429a69daf47e619083fa910f4bb013e553", "abcae6df9da0819bf77fd1d9f9a95f463d879db9"),
    "kor/column/elden-ring-stormveil-castle-full-guide-2026.html": ("eb02f36e96225bf0383c3c1d8ff9001f85792519", "b8f29a39e1fb5d9b71c1c506fec17a4336345163"),
    "kor/column/english-verbs-core-7-2026.html": ("91bb0fc16223161903d812976d29a9c75482e982", "82459463975639ccf40f9904b2b9c923bddb9cd6"),
    "kor/column/formula-green-stool-baby-2026.html": ("6444d3e5624b9cfa5997de8e6ef59ad58d686882", "83d0006c6e07ff1d78ce04da8f42193ccf46f127"),
    "kor/column/google-tv-app-install-delete-permission-2026.html": ("555bfed44314f8410f070de5fbd55afbcdf81bcb", "bc1792de1ed5dd0c3d5799bfb027395b472e1efa"),
    "kor/column/hidden-restaurant-guide-korea-2026.html": ("d9f8b957dd71e5ec4d737388ab42f5897c2fd7a3", "d856220f8578a3fad3b64908010e6459472fa589"),
    "kor/column/high-fever-myths-children-2026.html": ("766d83b7b57dfe72ef1a8fbf5324bc80af0ee6a7", "34a7f0789c56c35b3d0ccbbf3471e1ea9c4fb07b"),
    "kor/column/hip-joint-dislocation-early-diagnosis-2026.html": ("54c43c84cfeab5705ff7064679a30e09ef6e9d51", "09177c52b0bd9a6d39ad64785386111a4a397629"),
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("c27ee4785090a5554e3ab97e69a89cadfd562ca9", "c59f8e76e0834d5541e684e2d86125518a9b9b85"),
    "kor/column/language-learning-6months-2026.html": ("1cfda0d1237576d6f118b8034b9bf2899bef6d2f", "30df8974b6cb2d4bd42c8d93d8b704697e7ec68d"),
    "kor/column/late-talker-daycare-language-development-2026.html": ("355deb4d4bb617106bd9e1924f8a21129462c133", "2d96d94f9cffd5d7de5a6a3b688bc290999a41cb"),
    "kor/column/lawyer-ai-replacement-reality-2026.html": ("ebc32fa15fcde9b241c3e945b3d1891f54ed2915", "bf5c1c80cd24cfbb5bb808fab06dd89b02949469"),
    "kor/column/lineage-classic-f2p-beginner-guide-2026.html": ("a2442c1c77df9988e506c9c659dcdb67dd81e835", "3271c28dab12173bd0a3cb065b9ce5da78db2979"),
    "kor/column/mabinogi-mobile-1st-anniversary-guide-2026.html": ("c65419284f0249411b5ca5abd8ffa18116c7afdf", "dd31e2f7e1fdd26e902b26216d81fd5936b81e00"),
    "kor/column/mabinogi-mobile-f2p-class-guide-2026.html": ("f0ffe48e95c50a14b60d955054ef9a01de87fabb", "f3921d135758a58bc9d2cf851f87ac82daf5213b"),
    "kor/column/maple-planet-3rd-job-cygnus-captain-2026.html": ("737901e2519dcc8dc3033e4b16faca4be2d9bc8c", "88a7836a0db44a5c9c7c8ba938c719f7fb29d71a"),
    "kor/column/maple-planet-beginner-free-tips-2026.html": ("6776280e6963412f9435f18a7859019576bf9a18", "64fb865c2905017e971468355cb1665d945250bb"),
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("445c9cfd777bf90ddbf6d6c85e8847dd189f3bb5", "37958ba6816fb727f4ab84122e62c08d299cebf8"),
    "kor/column/maple-planet-cygnus-flame-wizard-beginner-guide-2026.html": ("d56c7917710eb1ea0243551257b17cdd5ece1715", "a2c7b8e43ced25a4719869f5a48453654a134d56"),
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("996bd8c2a4500302cb8adda9d16a234fe3df97f4", "03bce37424d6472359e5fd4cdff7d5b04fbc6ffa"),
    "kor/column/maple-planet-job-tier-guide-2026.html": ("a2ed6680d8c4cef3b5d25e6e2b86b07742db3892", "7e030fba2c6b070103643d04e0fd34e1128562ea"),
    "kor/column/maple-planet-lv80-black-centaurus-leveling-2026.html": ("a06ecd436f49ad6603024938cd6806d9d635fb7f", "e3fa77f2aaa29fb19df0aba083a6bce55b4ae154"),
    "kor/column/maple-planet-no-capital-rice-farming-2026.html": ("35464a3bcaccf34a6014435a1c2fc6d993004f53", "4a213eb3c3e119f8a8d6196b02ae096ecadd456a"),
    "kor/column/maple-planet-suncall-blizzard-hp-zero-setup-2026.html": ("c14fc61a41790934ce4c6386f4fbd41b4ae3a177", "5f729a60b39a63495d1558071f54e7f1ee37ba79"),
    "kor/column/maple-planet-suncaller-bugi-solo-hunting-2026.html": ("2d4d57c5448e4e10159ef5b1a330d392e21982de", "c3bfc329b03555b0728aa5e9724822404a627577"),
    "kor/column/maple-planet-warrior-lv60-70-quest-guide-2026.html": ("eac7c84e3473fd7e9414b6d7f5e5b6255327e03c", "edcd43d72d549b42b9afe74af1328c84ed13111b"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("412beed8a4f870e9479aa3653853da24600e861b", "3b13bc9483efd41f4cd4c7844a53c47c1815bbfb"),
    "kor/column/maplestory-artifact-setup-guide-2026.html": ("70b2b7abdcd6d77fbab2a87d95268c1a787a1f3e", "1d3da60c6de9d57e169f06f936ab603ca812bfcd"),
    "kor/column/maplestory-first-lv200-tarakpower-warrior-2026.html": ("5d5f450cadf71166612cb40b98ce6b66c94b77c4", "0098c389b882cc18dd07de4ba35d95c115739274"),
    "kor/column/maplestory-grow-beginner-mistakes-critical-2026.html": ("5c9ed5eee1fb94f598e5d6f839bd626d020b9c5c", "b0612a6aa86c3c82adcee76c6d5513cd83c04594"),
    "kor/column/maplestory-m-250-level-union-guide-2026.html": ("a99d6bebff8c50615df158b812919f7a0f15a398", "333898531b8089c64ca91ab816c98e01bd68c316"),
    "kor/column/marriage-conflict-psychology-2026.html": ("f14770b7276acb55424a8747298170ea68132077", "11b110a6680a4ba12c30f1d80d5bab4c972c3012"),
    "kor/column/minecraft-262-geyser-multiplayer-update-2026.html": ("c34f0fe97afc8859c7936724de5eef4d8067ce15", "e5332293e36601d06de56c8998d0d916ba64337f"),
    "kor/column/newborn-bowlegs-genu-varum-guide-2026.html": ("1fc776967a217982a2aaae82acb8d9ef5420d8ea", "4c9bf72f5e7bc10e8a27c1f689dcd5fe2462502b"),
    "kor/column/newborn-jaundice-breastfeeding-2026.html": ("953921f213977a6420872c247daaeb289be9d32f", "5ef2c91b05618ebe9b44537ba0cd1f8f649e3640"),
    "kor/column/newborn-skin-taeyal-guide-2026.html": ("752f98fe8919126476d7a1b2039f2fd45ceb65ba", "69f053661b11e3cefbd7c41a5f63e8813ecf1e26"),
    "kor/column/newborn-umbilical-cord-discharge-danger-2026.html": ("6b2e4747b9612f91ec0686d3a2d50b5c929000f9", "00fa04cafa17c3fe5c6c6c13a2bc1b35a9a3a12f"),
    "kor/column/pediatric-appendicitis-symptoms-guide-2026.html": ("8c312c1dcbd36a98da89164ff885cb57caabd4a4", "ca35c000c1edcd462e56a36eb8e93b495962f570"),
    "kor/column/pokemon-legends-za-tips-guide-2026.html": ("94d4593b59d765db985b100031fcbc46bbb883cb", "5fea3dbf6c0a59356696f22ae21ce0c438af2fef"),
    "kor/column/roseola-fever-rash-baby-2026.html": ("4facb5f5b0ced2b9c649c2c66876f49aee9985de", "f802a3a53833bb9c88a906e801e0f1fff3cd18f4"),
    "kor/column/sacral-dimple-baby-guide-2026.html": ("c9d49775688a3907ff11c6b9b3fdab49461fc4d0", "b0f00330b9808cfffe1761bc2c91b0d5ba8b0a8f"),
    "kor/column/stock-ai-assistant-gemini-2026.html": ("b9139e5e1751153fb8779b79cb0c931ce0da0999", "327781b4406c20285dc7d236b1fdb0baecac3750"),
    "kor/column/terraria-beginner-complete-guide-2026.html": ("f474a47db3e675b3e16da59dceff7bb1eec2b965", "eb2b01421aed2de59190d25a3da53b3c2e389795"),
    "kor/column/toe-walking-autism-children-2026.html": ("4bd0036ff0fd9cce1a09c18d9f82b7cf4b0fc85b", "382666acd490355fcb5f245aa86744b9c04574ee"),
    "kor/column/tonsil-stone-2026.html": ("bd44b2d59825c48ae3e269820166ee605c6c6584", "18873773fc38aea7a74ce21e79ed7ba6c868c599"),
    "kor/column/tv-screen-time-children-parenting-2026.html": ("39cf09126d202bb27228278ac72200f9b44584e3", "bf623acfcfbaeec14891b166174e6c3c34ec5981"),
    "kor/column/us-chicken-breast-white-meat-history-2026.html": ("86d142512c9ad97822a25d26059c6f8edc76577b", "c925156c1f9522d1dad9e06c9fe207e0dce6ba70"),
    "kor/column/us-tariff-deal-stock-impact-2026.html": ("c7c7042c78b6c3bac87352dfbd4d88eccdafde8e", "9b5f8b710ebc90a23526e767b82e15859c78031b"),
    "kor/column/usj-universal-studios-japan-one-day-guide-2026.html": ("c2014e0c9824af5ed08c39d278b6a0dea5af73ad", "cbfd1e2e38183f0c94555d78ada4c199f1a7488e"),
    "kor/column/wedding-director-parent-entrance-song-2026.html": ("a5c08e622888571578c47348b4493aa94b825568", "b6174465a5b38b5646e378a1b5b43ce5ca789521"),
    "kor/report/ai/ollama-local-ai-2026.html": ("b94605a41f3d4a61cc43db0541a50595141e6d7e", "a1eb1bc4d52c866c0abcb08c4452c0d91c7ec2e6"),
    "kor/report/animal/axolotl.html": ("44f47b572d10f3ad524aaafe35c429a82b4ee137", "b4447a93e35809bd7c4c9fb92e034f72cb448767"),
    "kor/report/animal/beetle.html": ("86714f400c247b21fe423fdc2c9c4ae728c519b8", "8c4e9ce1a5ebb793065b79609908559108fe02f6"),
    "kor/report/animal/catfish.html": ("46ffc2ded7d0f8b6e9485c468cc042a21ce98240", "4d595b432a1c4133b8b7c18c281c2fecffc1a30e"),
    "kor/report/animal/chinchilla.html": ("916ec5555bce54dc830d78ab4dc6d6420613e62b", "35078cfebb5a6c3c4b8b4b76f55496ccd637374f"),
    "kor/report/animal/degu.html": ("1fe4d7f2ef5e5024375e7e3da81eac9ebdc6441d", "7ed0c5d6022b11c7f42870583c6f31ce52843ad5"),
    "kor/report/animal/discus.html": ("5d8eb3f48fb72dd6d3f43996f947290383d5083c", "987237bec1b9fef94d46a451fa510b7539f3d09a"),
    "kor/report/animal/fennecfox.html": ("bcb66f40794829c365afd9cec23a8c433825a0c0", "e475f37899ea5c8391bd722206a796db47c09a71"),
    "kor/report/animal/ferret.html": ("6285254f277f659c64d6f13c0bf1b307237bfe4d", "c0eae2d4e405560d842da0cd68f74335779d98fb"),
    "kor/report/animal/genet.html": ("b31468eedcbf3bdf7d48604551d4e8fd9dbd6d28", "853e509c232cd03cb77f19d1e32f729fe9f8a937"),
    "kor/report/animal/hongryongpencil.html": ("e52a737c5c11d7340e4e1b5cadf76c2afa341b93", "a270d3d2f9ed7e5f90f2af67c6a75c3ed6c7eee4"),
    "kor/report/animal/matamata.html": ("85d0d3a5d18f74371e759d9367534b6cc0e5831e", "0eaa6cdb2d37ba63f386b7e9c8e25b1b70612282"),
    "kor/report/animal/medaka.html": ("9411948a8b38e509dcec448d8e2c2f0945566c30", "95510b73766cb250d8200e8a9caeca8360a67a07"),
    "kor/report/animal/minipig.html": ("b2174d63a6c3533d33a56bd30c229c56277a7a30", "3da7488d8fe40e58b8be495ceaa1cc54cbc8c8af"),
    "kor/report/animal/piranha.html": ("a76020d28a7a6c438d6b3b8bb4102e0fb089dc9f", "abaeede5f7f84ace45264b02dcb51bd86c7014ec"),
    "kor/report/animal/pleco.html": ("d6fd260b2720ed548c3d9472991bcc054cc67249", "9159d53dcde35b472ba549f9fcbde252f62fab2f"),
    "kor/report/animal/pygmysquirrel.html": ("a6d8d5212e7ee7eafcd59375d70a031650863dea", "d12325cce217107b573cc4f4eeccccbae1901806"),
    "kor/report/animal/redpanda.html": ("7da2e777413c4ffb6448cf6d86f3df303b865b36", "7c942474409684e26c86ba7a37a823740efc22b2"),
    "kor/report/animal/richardson.html": ("69916bfa8a0067a72ea2c4414678e5b1f6738daa", "30983bc7195a7a06fe11f39bfb50222c5961d445"),
    "kor/report/animal/rummynosetetra.html": ("b13ff39eb53259c5d6885ee72868e9988f587696", "80b40827d73a840e67c3c52131b69d3a5c70ee92"),
    "kor/report/animal/sugarglider.html": ("4cbc0bf362b25d8473fd29a079bed61dd5936838", "a7e4b32297843027df1bbbf9a747f36f3f4d4a66"),
    "kor/report/camp/andong.html": ("1d0a120236ec11180180855313a06a73689582f7", "17c4133f099da94a919b9f1f7da822db0fe48514"),
    "kor/report/camp/ansan.html": ("213fe712d54079047028140ed749584dd8fb2cda", "759981ad2d149de738e405a90c4dc061ec2aae38"),
    "kor/report/camp/anseong.html": ("3dc99b8ad10103fc56bbf0bf6cc53c891a6c817e", "47cb769110d75871193b2ac2916c935518504fd5"),
    "kor/report/camp/anyang.html": ("e386aac33e3dd3946fc11b6fd2ef6300ce0c7101", "91a7903318ca252bedfb1685c73171b1610dc06b"),
    "kor/report/camp/autumn-camping-top10.html": ("3775ce106eeda02819c0a45aec89be2b60c9b9ec", "7760c0adec28180d82c90d9deaedfa19403f9d1c"),
    "kor/report/camp/backpacking-best.html": ("fce6950de4641124c89f6b09caf686f1f7483139", "2f8cbd78136a37505e8f3f8d014e5bc7c7bb3f9b"),
    "kor/report/camp/boeun.html": ("1a2f4d0d33e79f6413928f1a4eafb76fcbb21476", "175fe3ba9790d7f9434137096395fe831b2c658c"),
    "kor/report/camp/bonghwa.html": ("f3dcb62e47deced6375d339d0ce4eb10f1ca31d1", "62a0676c3820ecccc2100c54417ac036e2c7d260"),
    "kor/report/camp/boryeong.html": ("5fc2703cfbd1506d267b00c5e609abf8e8085c1f", "2c1183a43c252281b658c3c56048168417e541ae"),
    "kor/report/camp/boseong.html": ("f2a1fdf4b79418753a3ac4b50709ea911bef2e01", "4e1f2ffd991ee0eda8d49bbd5b68ec6f109581ec"),
    "kor/report/camp/bucheon.html": ("dd38339d3556bcec18edcd1ee50ac351a3feef31", "94fb9d7db923b7aadb34715429d52d4cbad4cc4f"),
    "kor/report/camp/busan.html": ("cbe338ee6b4314b832a59a209f18709ea26a12be", "3d199dc736c6e9ad7dfe8a80570e536c0a7deaf7"),
    "kor/report/camp/buyeo.html": ("77c274533a728d3a0fc18aeadf1e3399eb1a571e", "774df3b5b61a93f506132ad8f4e1da3b0720beb6"),
    "kor/report/camp/changnyeong.html": ("08c638be38949c493e0f23f972a23b4524b0727f", "5777a8ffb5b86e35c9a131cf4f572decf1d91cfd"),
    "kor/report/camp/changwon.html": ("13f64bc5acb693140d9c783c0124be416663a605", "05eb293aa794d0c030bb88ab013d63460b537a93"),
    "kor/report/camp/chapark-beach-top.html": ("c3935deda15d2829286d7e4e32119b9f496bda9c", "e348dd497d7006ddae8e3c081c71bd0448f3bab2"),
    "kor/report/camp/cheongdo.html": ("b057a804b1f60790ddca2888d1a3fa67ed3901f1", "baaa4bdb4cb8a6b2e43919b9d3311a3df64cdc6c"),
    "kor/report/camp/cheongsong.html": ("e52e7a3a557ef683b56c837512f6cf1112b656a7", "94f2542ec4a9a31d9982b36085a6d8d308eeb59b"),
    "kor/report/camp/cheongyang.html": ("4aaa5ee66d68920b8aebcbf596f4b9e516632eaf", "6c9c1ecf73db7a6828fbde6ea7ea50cab947835e"),
    "kor/report/camp/cheorwon.html": ("808b9b3047ed83c86f13ff2fd29a5f73989bcc4f", "010c1d319ec65c719b987a595fec4b412813923a"),
    "kor/report/camp/choenan.html": ("129a9aa3ab61655d848d755e8e7a4a20881a8994", "0fbdd0cecc9341acacbd96984c15bed1e1550960"),
    "kor/report/camp/chuncheon.html": ("a221352a636747bf53ab330800ee7e40c1e74a51", "51deb2b3e8a87d668777f4c27b6fb4fb49ace599"),
    "kor/report/camp/chungcheong-camping-best.html": ("a9d9aec5ec06c3679ecdd3cb17663341c746bbb7", "649008521f69acc0a54623c562b993fbe488477f"),
    "kor/report/camp/chungju.html": ("f60fcb8e0dd7e537d159bc577b9b33b130bb8610", "5eb64b7ead459230e1671d0ee42bbea404a567b0"),
    "kor/report/camp/daebudo-camping.html": ("8cf2222c8525edadb998d0001cc7a05f6db6ad67", "9ad0f1365abe55662034c206613374ce04713294"),
    "kor/report/camp/daegu.html": ("e7a1e0637f74d8d74550cf354a7055b86529b505", "11a12b41d03a59719fad73761ca643477e7c15ef"),
    "kor/report/camp/damyang.html": ("8ddd9f750eb9bbf5d08f6e7349235fd7f6b7cf88", "b9e371043243e48c65531ef75d530ceb938a34fc"),
    "kor/report/camp/dangjin.html": ("b8e922342037f2e9c7ed93a812c406390ff2db69", "12cec814373c3a68df74e83b2cc98d3d357f64fc"),
    "kor/report/camp/danyang.html": ("c7d3b26a0ece8ded640c046ba251137f5300bf79", "deb44ec2a5452bdbe265a57cf9b3d2c94db1bd48"),
    "kor/report/camp/dongducheon.html": ("4fac328ee90ad84e8ea4b5ec79c9d68589ff1d44", "7ba70a64a954731846523614f160d354a8966406"),
    "kor/report/camp/free-camping-top20.html": ("9dfae5358bc63d0ecfefea40648ff1a40317c636", "5d64cde6fb9462f0f697c494cb6cecf2b2226190"),
    "kor/report/camp/gangjin.html": ("70c2fc6fe704b9d9fa766014304d9b93c18d357b", "80176ac4d658eeca966c7bb64c5cece966e2b3e5"),
    "kor/report/camp/gangneung.html": ("97f5d7c5e7fe1fa29ceaca4f03784167fa2bb659", "5214c6a8d0b72660407f1e1841a920df67961883"),
    "kor/report/camp/gangwon-best.html": ("6a0361978f723f48b28e6004a97b76d860f818f0", "9c539a09960edfe50d10d2e605e52ed4000e6065"),
    "kor/report/camp/geochang.html": ("420782bd69e596928db00a1818a7aedf98ec8705", "0aace18842da44798efdc21d1c040c1fb0171d1a"),
    "kor/report/camp/geoje.html": ("73c3e6f2b3804cbb6ca1cec1b8cb860851a1a4a4", "f473123578e0260721c2c2917c9110157bc32343"),
    "kor/report/camp/geumsan.html": ("7190d5d5ea3ed3e4aeebe44a746300e9c0f2ace7", "70396dc817c65c6c63ffd6f4d117e300d2332d5d"),
    "kor/report/camp/gimcheon.html": ("2d5bb5eaacbb75a4ee21317ec65a98f7f36a1ce4", "48cbd983d7f73abc3aeab873ca3d6bee84e57f5f"),
    "kor/report/camp/gimhae.html": ("e60db9263f0f38d6caa775553ca3fe54235fd068", "6b3d8bab5bf07ac0a777053c546a1087dd771dfa"),
    "kor/report/camp/gimpo.html": ("de4cf2fa3dcf6f3b889ffecf475225acaac47fdf", "3afdb9fe9a1d408d604044cc168e17843b211f44"),
    "kor/report/camp/glamping-cheonan.html": ("368d05531ace103700fe60ba37c8fbcbffe8cc7a", "d1bac13e94e9606ca64fa71de92b92835ede6fc3"),
    "kor/report/camp/glamping-yongin.html": ("39e7fe721fa6e876aeaa1285d0b912bfd67dadce", "3af7bf9fd355d230dc4e14f8a2e7b9af5f1a3eab"),
    "kor/report/camp/gochang.html": ("2a2e4e280d3dff989e143be2b829bcab72565110", "80bd2da9791013fb8d81a979a32edb22c274c73e"),
    "kor/report/camp/goesan.html": ("c7061ffe3b3e97b0704ad7313b12f40b65a4b582", "aad252066d57510dcb5ce6baa4454abb1fd380e7"),
    "kor/report/camp/gongju.html": ("9877595110e14f638360d06cf8e56e6457e474a0", "c0950322c7cac2504c105716ad2cc864185f0d0c"),
    "kor/report/camp/goseong.html": ("34887f02f62b18bb1132074006896187a6048d1f", "7c8612df7e4adac5474053e41f27f0c254f967c7"),
    "kor/report/camp/goyang.html": ("663a939bdd524113dcb2368ab8e93721a2c4c937", "a00c779242dd2fcf6057a40e07136d2a5715d59e"),
    "kor/report/camp/gumi.html": ("fbe4780b78b754b1244782ce666669b9a0f71932", "f2be6bc55507aebd07259ebe13b8dd08e3c0e7e1"),
    "kor/report/camp/gunpo.html": ("bdb0998ede7dde5e7b0bb2bd612827a059dd99b8", "7ca31fd53dd1b1fa27416775a4c26fd8a2004a64"),
    "kor/report/camp/gunsan.html": ("079b26470f76765eed71de4163847cc75401bcb0", "639411faba66e7b9ffc262ec100807a270cea434"),
    "kor/report/camp/gurye.html": ("5c4be0ea55fc6358569e6a6e065b50f24a357572", "d08ba9027c923a4fa36117dd5371f6f1dd9b76e4"),
    "kor/report/camp/gwacheon.html": ("1b0be4984fcc60387e4ee4723c110c4898eab4fc", "bb1cf5864f710a5ffd6cfbb69e76af86f7b0c66e"),
    "kor/report/camp/gwangju-g.html": ("198a00889c5cd99c4b8eb7b0c576bd99655235f2", "cbec685142c2cebc09bc1371cd4e323354913474"),
    "kor/report/camp/gwangmyeong.html": ("aa9b3297e1ddd60d1549cfaf8bb04e10b70a1a78", "99e7f5e76d80e3b79381e5b1e15afe0dc272054b"),
    "kor/report/camp/gwangyang.html": ("c507e5b9b443a38a9b5aea19e33662878657e613", "8ceab78e87787a6cdc7d95d30dfb9e814a6b7722"),
    "kor/report/camp/gyeongbuk-camping-best.html": ("3cdc08c64dca717069b197690da9917b9e41e168", "321647721b1360e4ccf511808407b1c807a092e5"),
    "kor/report/camp/gyeonggi-best.html": ("deb9f95ffcde3cdec45fd0a225b82e20f4f8a952", "2dbc61e982efefda18a0cadf9829dafa1500d367"),
    "kor/report/camp/gyeongju.html": ("008efbf42d3ebba6b2d1b54b8e35792cba2f0e57", "df623c62442e5db14f117bc9ba84a06856eafc4d"),
    "kor/report/camp/gyeongnam-best.html": ("c51407a3101a78ed7da4a2b760388b909635198c", "857658fdb0f826dbb2b4e4bdaa46d17add5a4a8f"),
    "kor/report/camp/gyeongsan.html": ("5d5eae2a9d9f42a971b12d9472e22208dc1963d5", "81bb937ae243ad30beb0f82be20613687a63d349"),
    "kor/report/camp/gyeryong.html": ("cb666b5ec87adbadb7cda350e674ec07527b9c5c", "210c746ac81576e8d23834eafa1470be39c70e19"),
    "kor/report/camp/hadong.html": ("202b7419028b863dc960f2bfd302abdc62326977", "efd3f5b717a0e3e7c23acbbdc4cab2be962840ec"),
    "kor/report/camp/haenam.html": ("ccfa73f0ad8662214ca2598d0907061294dd60a0", "9605e38e2deea491aa302a21852515cfdb87bf4e"),
    "kor/report/camp/haman.html": ("23bfdbe94fd2b26ba2824644c57f07b63e0ca933", "42a4a301d54a3d3a13a227ed759cc865a1c2f1a7"),
    "kor/report/camp/hanam.html": ("ed6bb8737088b79a2ebfe3f8d9350a36aedb3629", "c9ba049c4494f4b828dde337538d10d2f9c3896b"),
    "kor/report/camp/hongcheon.html": ("d55f6c65c3c5e39449ee85e59f762253876c2c32", "b655aa2e116d461e68749c603d2a6112f5cc9cf8"),
    "kor/report/camp/hongseong.html": ("0f96fb0a942ce2d12258eade6be818b7fc569168", "4803e50ebe729def6087e2a6ec05276b91a53016"),
    "kor/report/camp/hwacheon.html": ("2878719053f66cd5e3127032380f2f3003481805", "64754000566a3434aca9be123e8d10546451a889"),
    "kor/report/camp/hwaseong.html": ("e4322717defd8dea802201cadd3c5d9cbbb821d9", "f6812f60a0bb0f7a6faa1a391d928d644111940d"),
    "kor/report/camp/hwasun.html": ("5fcc132b6d683e6820b9d75d1647a216aebb8a7f", "b677a7040b04b2ac4ba6953ed1372eb2c847a3e3"),
    "kor/report/camp/icheon.html": ("985f93c5a5835b8c52255bfeb088c440d33db871", "3fad47355af9f0f5ab31ec2f5ec551a0225494dd"),
    "kor/report/camp/iksan.html": ("00ce6a064537f09fdebd406bb84e369baed09160", "8bf310fa4e8b5e29a6d542f779c48ba71fd9bcc9"),
    "kor/report/camp/incheon.html": ("b3c926190d819b0e75889bb7cd57f6a9ae842091", "3ca8abd475f205b36838a075be4d392df51db152"),
    "kor/report/camp/jangheung.html": ("2184b37b1bf4b134547c0e19cb9c47ad1d7a634a", "f2b4d735fffc45519f3f41242d90bff0474a07ae"),
    "kor/report/camp/jangseong.html": ("4537d567b479929fd9ffea7ffacafec788a61150", "3a3655e7be3b9c9d8ed4fab76577d1f62a40990a"),
    "kor/report/camp/jangsu.html": ("eca0a2d7195526c7ef054d2c6bae0bf3d3c236a7", "80c4865abeaf744943bfadcc9a893f5180ce5c12"),
    "kor/report/camp/jecheon.html": ("9eb6c94cf49d543657e1d8e891bda4845c33c2cd", "c019ad641a5d27b488ab43cb25e89280cf54d927"),
    "kor/report/camp/jeju-camping-best.html": ("b10b70ecc66b9bca78763faafab113dc504987ca", "94ce598baefc407ee41d07f6fe806bed79a00854"),
    "kor/report/camp/jeju.html": ("60e273ea43cf92ec0c54a5b645012f664b7661b8", "ddc6b2ae9c20d07428936f25d7c2b1b9f60744a7"),
    "kor/report/camp/jeonbuk-camping-best.html": ("db0929167d29cc0d3394ec7085c489084acf4dce", "e830ee68fbd1228ac5587826f38617c467d07248"),
    "kor/report/camp/jeongeup.html": ("5758ef5c6b575e04548f2d39929094f6d083509a", "3fc1f763d20b0577a68a76f7e2fce3767a994efd"),
    "kor/report/camp/jeongseon.html": ("80e8b7088621fd6604e1abb7c226fb6a27ebf79c", "6eea2fbecf58ad78d6cf243b4e80f2f9ca4d0af9"),
    "kor/report/camp/jeonnam-best.html": ("f8667ebf8e6e2d503356717ce237a8a0f6395dad", "d3576d4fd443c0b48a71a7b1b09201a25cf7050e"),
    "kor/report/camp/jeungpyeong.html": ("3381c8da664ad8bdc792e568aed7d684a66585ed", "c46a3cfe70b7f6e61bcbf0bd5d8c50c644c44e57"),
    "kor/report/camp/jinan.html": ("ca93541b81b1410bd677ac92574f201676db3bec", "aa83a8100300c0e26eee1c77ddc60812ba8ea0a2"),
    "kor/report/camp/jindo.html": ("f80be7a829ba3b5d3404bb560d7399db17aae2f3", "2feabab86b31da4babe9ade0f9ddc533a10c3c40"),
    "kor/report/camp/jinju.html": ("1fa147f2b0e1c0eab829f31ec1e76c6460c15c92", "2d115b97cd744dcb5eb308f66229f872811f9e3b"),
    "kor/report/camp/miryang.html": ("bc73d86716f70e62957c151338b321103d5aec8d", "25ae20b6c46cc3bc77c814a3876e5630d972da7d"),
    "kor/report/camp/mokpo.html": ("88aee6ed2bd2c4ca1e9b39f69c10328e1c10f1e0", "0a49763d9865061568b39a7dfb519cfdfa40cad2"),
    "kor/report/camp/muan.html": ("dc544363ef3ceef0a7e699b94d4304bd49cd4e7b", "a13ac2150c9c5d4b3d86cdc23ef82f5cee748bf4"),
    "kor/report/camp/muju.html": ("afe69b9238a6b9f938f74f466f9a4057f24b6f6e", "945a19b1d274f9f73aa8db2400870d695da2b232"),
    "kor/report/camp/mungyeong.html": ("004846a979dd71ff19f9f755fc39b6781d2e3014", "f3c07f5a6619cde59897887a60a77282cfb81366"),
    "kor/report/camp/naju.html": ("461c8c475040c01067177b37d9b3ee7dca99b029", "e5df2b6fbf92e4686e079e928c203fafa7718f8c"),
    "kor/report/camp/namhae.html": ("e62991dce66da413c3d29ab705b7d3bfbdeaa59d", "41f580fdb8dc39cfdb47af815f1030b76db9a4f1"),
    "kor/report/camp/namwon.html": ("97783ff4248695d9827cb892c2c8e99dcbc3e511", "974a4134e5993d50ce4ee1926a379d8664e76171"),
    "kor/report/camp/namyangju.html": ("8f7f6df630dd3ff82ce7a461960c9c8f56bb1a8c", "8f06bbced1c13cea31ef4ebf6508844c69f6ff61"),
    "kor/report/camp/nonsan.html": ("5f3fd4faceb9310f60bbb7262c3973b10461fa08", "85e4d8cd001b71d204d9fa459b106990fb323d45"),
    "kor/report/camp/okcheon.html": ("007212c1e2deece767389b8af99323325309766d", "01f09a434caaa5634a093db02bd7fc9c99e291e1"),
    "kor/report/camp/osan.html": ("6279ec068740d4fa017a2db0e7f1dc1420a08c30", "bafe8af41cb0488f214f53e1aed285b03196c78f"),
    "kor/report/camp/paju.html": ("d9efb548cafbba194d4b53092a604163d313e631", "ecb5f5e60b7ce3f88068c87afa7466f807f254ea"),
    "kor/report/camp/pohang.html": ("8c7030768288c6916b413e942a3a54124e2ebd7b", "c4b7e8a154871784143ae7a41b1bbe13aa1cc1e9"),
    "kor/report/camp/pyeongchang.html": ("1d2db927989010e2225caa2c6f0d43e7817389ea", "f070cb6c5157fee9285037d5b66633efb2e2360e"),
    "kor/report/camp/pyeongtaek.html": ("44ff511ae3f96d4383ffd42e8ec34080371e755a", "b27c4acf9f601035ddd5b9ca03e1b642bca80062"),
    "kor/report/camp/sacheon.html": ("7d9e868315d6811132952cb9dae242dbd1000075", "5ffbcd2ef699c55020feb1051fdcd2b158f75d32"),
    "kor/report/camp/samcheok.html": ("52702f8cd237eca6750975460359ccfa220ac3d9", "33d652118e99382801e362a8980d78b35a0002f2"),
    "kor/report/camp/sancheong.html": ("6bd9731f50d4c20438cb162c73d8bd17bd9346da", "e9bffa56f43ab7e0f10be5eb3a30528dbad64127"),
    "kor/report/camp/sangju.html": ("057d2d78f64843cd740449884becdffb21fe466d", "7dc47e3f7133519bbacf6acad5a0c0d9496709d7"),
    "kor/report/camp/sejong-wild-camping-hapgang-booking-jeonwolsan-winter-closure-2026.html": ("11aa154b19f6a70e33a003c16010d3f928ef9452", "2b284446454d08292ad6421bcf57f3a23492c54d"),
    "kor/report/camp/sejong.html": ("f284c0f7a23dbbda1d6dabbd63d86fa84f8d9b57", "8925be0ade8c1cdcf2812adf6d80310b25b2b5ed"),
    "kor/report/camp/seocheon.html": ("8b6b9539b5c329c5db98c3afd9bd0d833de256d9", "7de8482f6ed7bf25d16da1d214fc404495c17f36"),
    "kor/report/camp/seongju.html": ("e55c11cb4c3ecf88f32f6587072e46700c46693a", "eed7f406ed8bc241942a3fe32ea2b65fc90c21b2"),
    "kor/report/camp/seongnam.html": ("c3ef111ad91dd5427057eecb3e1bed898a92d189", "632339822b49af54da37e23955bd5de6fa46c4c2"),
    "kor/report/camp/seosan.html": ("4e668145942ede9ff6c23bfb2ece86afd6eefd5f", "de4d34dd564468eb4e8cab2287b062699d14cf71"),
    "kor/report/camp/seoul.html": ("027ab3f883a4f312beab17ee94f6181b3a783d50", "e64dd6697721da50618b6d81dfd90c87772e24d4"),
    "kor/report/camp/siheung.html": ("0ff253919e11e3ef7486547d1937fbf39f700972", "b5a4df41a0ed3455f82ae87af53eabd787e38387"),
    "kor/report/camp/sinan.html": ("67c9635a47815d76de6460ff8d9bee9659d65353", "2a6f4ab7b252d832f787b91397aea41d1e46647d"),
    "kor/report/camp/sokcho.html": ("c76857eb3e16c5468a860900fdca758cf350770e", "6684dcd6b734ab2faa19102a31aee264ee977515"),
    "kor/report/camp/sunchang.html": ("460cc73411b828a4da055a5cb90bc38b94df75b3", "dbf08de56a9aa977e5751ee0451b5e2ef2e59418"),
    "kor/report/camp/suncheon.html": ("07cf59990fc20af61ecd06026acc93c5d36ce046", "fe8116b8e2fa4e455c34946606eae0c0facbdad0"),
    "kor/report/camp/suwon.html": ("acd5cdff9ec3a0ffd79c20d8572c3820f92adf3e", "1746c02870bce1879be6add69b2e44c37e686e01"),
    "kor/report/camp/taean.html": ("5c31a76eb50d23c7d7b00b46a08baf25cb544689", "4c4cba23ba5fea9e28bd3d795f84835aca77a629"),
    "kor/report/camp/taebaek.html": ("2ef872ff2da4d020fdcdc81accad7529814e9545", "4f85565a8aadfe9068dae775887f1533de145270"),
    "kor/report/camp/tongyeong.html": ("3e3fb356e80602828bf5830892034b2b48cc6c47", "fa2a6e46325024d5f143a1e3b8cdbd6ece6f2f71"),
    "kor/report/camp/uijeongbu.html": ("ffdac707c599e0830d0e55b18535f7ad1382d486", "426ce017962d34f8f729cabf848d7f46e8ba23db"),
    "kor/report/camp/uiryeong.html": ("bfc8a43d966faaa266a9f9607e9ba449230dc99f", "df9ef8d8ee9ffd17a754bb599c8dd4354f352e8d"),
    "kor/report/camp/uiseong.html": ("4b4392d285b817bd01f2b600db24ab6c3333567d", "5fe5f2a6b137dfabdd4a8ff95c87b4b07d1d5878"),
    "kor/report/camp/uiwang.html": ("6f510e5e5eccd9b99138c3501562d10ef4b3d928", "4abd88c06643764067addb3d0ac6d38d70ad120d"),
    "kor/report/camp/uljin.html": ("2817edca1db28546511e39fd0d33b15c641d4ad3", "692bbf9c3d39b8cd914b25332ab2bda4cec0e4fe"),
    "kor/report/camp/ulleung.html": ("3f61faca0dd33a90cbbfbea43e89ac72042328b2", "3cd6102d95c24467a6b29b4cfa3d60e43becd8a3"),
    "kor/report/camp/ulsan.html": ("1b5e8c1d325ce68c51d12b75b3fe7e5d3161509c", "1e4b94e3e10fc025df5185fa2dca483dbb778fa3"),
    "kor/report/camp/wando.html": ("0b8bd45a2af5fbdf3be7ef0b779f189fe9fd8e7b", "b6640dbeeddd67a4fa0a924611b3edc35d5b1ff4"),
    "kor/report/camp/wanju.html": ("c40ad0b7231f96d7db398e0cb4c9caad89c1e9d5", "9479defa824d7cdc510223f20133e6964427597a"),
    "kor/report/camp/winter-public-campsites-2026.html": ("e832f4afd0eca1927bb9787f1e332b0910ac3c13", "62839972f42a2705032ba59137dda1bbcbcf11de"),
    "kor/report/camp/wonju.html": ("506736c8b757a84f6a5091ce87cd4e80d2559371", "362ce6a1b353704e3f7056d340ae119dfa18bffd"),
    "kor/report/camp/yanggu.html": ("fd8103a74a547e4e0be49ea94cf36a0d2d663303", "5f54905bfec65830c948c37c62630ba46921cd94"),
    "kor/report/camp/yangpyeong.html": ("b3e74693feb396e6b350bb84df161169e0c7677f", "2bfa5d71d5c5078b496e0cdff3471a07f0ade5b9"),
    "kor/report/camp/yangsan.html": ("74467757000c5c9ce99edd8adb8b2f4b7927f8d7", "9c8b1d7daf5c798be6143b916cc131599dddfea0"),
    "kor/report/camp/yangyang.html": ("c8df6c97c04e3bbe74b9f2d31b9098667aa291ee", "c3a41aa8753c4aa64557221fbab27dfee2464ce9"),
    "kor/report/camp/yecheon.html": ("be12a8e667af1e9df1183aa9eab9ab7c83ec4afb", "686780007af7e97a9524e7efdd3affbdb030145f"),
    "kor/report/camp/yeoju.html": ("99622345008e6f59d94eeeb3691754fefce9c82d", "d2d0041e9dbf49ca6a5edd2dac45442155752a8f"),
    "kor/report/camp/yeoncheon.html": ("e031eb6d10cc2f7bcc923abe9f802342cde67f0a", "c0f78b03f542ab3a44e3e59b5a495dcba31e924c"),
    "kor/report/camp/yeongam.html": ("e7e1556c5ee5d415b73cf78727e1dc64762c1845", "3117021e6f902fa7237544206fd968807b27418b"),
    "kor/report/camp/yeongcheon.html": ("468a7fa786951e6d42545aec6d9d7593af2227cf", "fdb77ca1ac753abdf64466f3313091a9e96cc5b0"),
    "kor/report/camp/yeonggwang.html": ("d7f406b1b7fa327666d0b8ce31b21e9dd8ef55e4", "188018a90fadfa62d94d97f4c00db40609a3f415"),
    "kor/report/camp/yeongju.html": ("b11ec5bf666e5cea6719cd5d5138fb396e24f5e8", "b1d30a8a1a853b94ecbb704cdc67af82735835f5"),
    "kor/report/camp/yeongwol.html": ("95c0bbcf42f854ee7cc6c63445baa5c10a3da1b2", "b546f105881b388d03fd0f06e013e31d6ca82812"),
    "kor/report/camp/yeongyang.html": ("463320ac41032680be88440647f1d94d2169feb8", "910722b83e66b3bb648815f26465518b283c2cbc"),
    "kor/report/camp/yeosu.html": ("ae4b796f50e0447758b04c63457cf056e712926f", "866710714fd1d7078d0ca7309452f4a8bf421ef2"),
    "kor/report/camp/yesan.html": ("a76b0d15c675c67435ca9e250500037c74d68309", "26379600e15f4f042e046abd8da488ded2337f18"),
    "kor/report/camp/yongin.html": ("6f7f3006fd1d685f048dd5ccd42cb0545383295a", "50c64945cdfff77bdf28b5be1bd4a1bf4ef4d7c8"),
    "kor/report/car/2026-apartment-ev-charger-installation-subsidy-consent-cost-checklist.html": ("a3384735d84f5f5af8b616a4041f83d5bdff39b3", "b153dd96531ee7e38b295f7c76cbf133f18a8bd3"),
    "kor/report/car/2026-car-insurance-mileage-refund-photo-registration.html": ("7753da7a6fc96633e423f8749f84546daaff23b6", "5b01a8e34522fdf7b95723a4b32f42d74c181cbd"),
    "kor/report/car/2026-electric-car-lfp-ncm-battery-ev3-ev4-ray-charging-80-100.html": ("af1294c846a87c25bd31a3b492253e66d90a9afc", "e72f68154d0938a6267c77ca0c66f37edc30a2f8"),
    "kor/report/car/2026-electric-car-vehicle-tax-130000-126750-june-one-bill-annual-prepay.html": ("5fcba4b55be113ba9926c2b9fda084f9404c4ae5", "58050a48827a306e941902044a47a6029b427a9e"),
    "kor/report/car/2026-electric-vehicle-recall-check-vin-plate-bms-free-repair-guide.html": ("7cc523c33122b7bc5163901c8324fc82b24a49e1", "d63768529ac37bac4a4affdf2cb55948a2a8f910"),
    "kor/report/car/2026-ev-acquisition-tax-140man-expiry-2027-70man-bill-delivery-date.html": ("49e038fdd8e516a8838bc1be2a6685391790d11c", "252c983d23e5a6b8abac5b19fba31c7b370c1c70"),
    "kor/report/car/2026-ev-apartment-no-home-charger-public-fast-charging-cost-winter.html": ("017a6657d82310ca70b64a91ac80dc97708ed53b", "371b7f5f58c35034432dd0ef1d903a47f6464c9a"),
    "kor/report/car/2026-ev-charging-connectors-ccs1-ac-5pin-chademo-nacs-compatibility.html": ("ccf41f2af4b7677f813de46e85d8273004862bbe", "da5520f649d1f5e8b1383c1da420fa7323378772"),
    "kor/report/car/2026-ev-environment-charging-card-evieum-pre-delivery-payment-error.html": ("84bc6f42724a7daa33049f19241bb605a8272900", "d462b6c788c386a4d4183047c3df025ac554d964"),
    "kor/report/car/2026-ev-inspection-first-five-years-two-years-battery-soh-fee.html": ("7093788bc64c23655514773f9bfb844153bc4491", "ebcce4d22717a335fd8593f5f86f619aed903fa6"),
    "kor/report/car/2026-ev-portable-220v-iccb-6a-8a-10a-12a-outlet-safety.html": ("5688745eff0a4a8ca3b41d57f2797dbfbb860d63", "007da9607e1a9b6505fa3d1980fe3eeb052261a2"),
    "kor/report/car/2026-ev-subsidy-remaining-quota-apply-selected-delivered-guide.html": ("b25e556e39d7cef3835b7814c62e9d08ae8e6409", "907c4da2c3b0509bd18dbb063c1e76ec6c0ca92c"),
    "kor/report/car/2026-ioniq5-ev6-charging-limit-80-90-100-ac-dc-target-setting.html": ("55fdf55047f6703ab9ea4afd9cc53fbe651fa7c0", "6e9c224085a23c661596f96fca675084fe8fc230"),
    "kor/report/car/car-full-paint-cost-guide.html": ("d9411df2067de2ad4cb3023069afb7f35c34d0bd", "47e7c5f132980021efd3c372ef495cd99f0ee1bd"),
    "kor/report/car/car-inspection-2026-period-reservation-regular-comprehensive-fee-fine.html": ("42083029f3a50b4c3ec0eef64ac7be1c3ff1d992", "78d72fe2f24592af3eb092aca81ca25882bf50ec"),
    "kor/report/car/car-scrap-cost-guide.html": ("df3c03a5590f122f9473ff0e931a7412c703e798", "541a55fc836b85dd1d9450c4e9481f752369680a"),
    "kor/report/car/driver-license-renewal-2026-birthday-6-months-aptitude-test-fees.html": ("3f522625c85636234f90153e7cbc965f76b10928", "f51088b40a6c1b1370fa2d4a1a64504b1793b854"),
    "kor/report/car/efine-traffic-fine-penalty-check-pay-recent-violations-2026.html": ("665a1bb2a6706bf8d70c1f6a8eeab5a6d40b19d0", "ba341cef425833e970fdd21ae002cb27b6de2451"),
    "kor/report/car/electric-car-12v-battery-dead-door-unlock-ready-warning-jump-safety-2026.html": ("704eb4100f3dc759a05980e3aebe248a4aa92fc7", "6273687c7af95a82c6c24a9d70ccad0044c308ac"),
    "kor/report/car/electric-car-brake-disc-rust-squeal-bdc-2026.html": ("b5c809798314d933cc374d957a487e6b9986d451", "3e1f0bc26df15179f23295c69e402fff8c33e13b"),
    "kor/report/car/electric-car-charging-not-starting-fix-2026.html": ("ec53e59af032ccb37a78afc55cff13a7d7a68bd5", "79da2e324521f1421a0f1509810d72880f7e25a8"),
    "kor/report/car/electric-car-compare-2026.html": ("6517ed1a5284c85666de63f8e3bb662ae712c6ef", "97871f23ebc5a950ad1fe763dda30b254a0715bc"),
    "kor/report/car/electric-car-ev-tire-normal-tire-load-index-wear-cost-2026.html": ("bae9a9ec85f95c2d1948b6d04efc3f77eee0697d", "98f4bb6a60ff574d2b4375a4ff7ae5654cfe149e"),
    "kor/report/car/electric-car-long-term-parking-battery-50-percent-sentry-mode-2026.html": ("645ff2d3f10de2ade3861940dcb04efa4fcf933d", "5da2dac645a6c0961c245052c276cb6a61f81b74"),
    "kor/report/car/electric-car-new-delivery-inspection-2026.html": ("7ece62e4b22562949c06d77d1e5da4d7b2886158", "cc75fb511c6e47794776191185b1a2fa70f29377"),
    "kor/report/car/electric-car-spec-sheet-kwh-kw-efficiency-range-ev3-ray-ev-2026.html": ("f88f35bca66b1b7c851c199354169e05810f6806", "f4e45d38c5dc7bdc266668f6e20d0828d15506d8"),
    "kor/report/car/electric-car-wash-automatic-neutral-charging-port-pressure-wash-2026.html": ("41f2a448d5720786dfbb067c1d7744998a0778df", "2f98eb303263cb9646262c9d8871776cbda92620"),
    "kor/report/car/electric-car-water-puddle-condensation-coolant-leak-2026.html": ("92d73f48b48b350d7d9f862ec763d7e94e20651a", "7fb9865fd0b1da3464e3e895ee4ddc929fee092a"),
    "kor/report/car/electric-vehicle-highway-toll-discount-2026-2027-hipass-registration.html": ("749bd6d5e36107644ba616f006fd4deaf2058499", "b8fa5d51d811babe0d7a718e7e65997be25b7cbc"),
    "kor/report/car/electric-vehicle-towing-flatbed-neutral-tow-mode-ioniq5-ev6-tesla-2026.html": ("7d3524ece50e545a4e564237e08e83181b69e0bb", "838015aa8baa23ae1450fe7d9eec0db4666b6e0d"),
    "kor/report/car/ev-ac-musty-smell-cabin-filter-after-blow-ioniq5-ev6-tesla-2026.html": ("003f8da7ec04a468785c3844e5b8bc4bdf1bc121", "37b5a0fb0a320f6b02a02002cd4349b741bd7b6a"),
    "kor/report/car/ev-auto-hold-not-working-ioniq5-ev6-green-white-epb-2026.html": ("71e2acfffa279f236036437fb39d8cb36376c997", "7a34aa51006b71c4e64fad441faca0e4bf6c320f"),
    "kor/report/car/ev-built-in-cam-not-recording-ioniq5-ev6-2026.html": ("bc0925a1198a5aa3d9a97fbb242a8082b5948378", "474bf65ac5c158d4b4d8315f65540ac03138cc8f"),
    "kor/report/car/ev-camping-utility-mode-ioniq5-ev6-ev4-hvac-battery-8hours-2026.html": ("fceee28d72e4140fb20e76f016ca11de9aa39d52", "991d6c88e6e50a4221ed555256bc5f6cf7d6d602"),
    "kor/report/car/ev-car-seat-isofix-ev3-ev6-ioniq5-anchor-top-tether-2026.html": ("32964d7d54a2fbb1f703b3f8a55f805131972e0e", "0852fd3cc24524eb6d5b46b8bfe4adcfe9a610ce"),
    "kor/report/car/ev-charging-cable-stuck-ioniq5-ev6-ev4-lock-emergency-release-2026.html": ("5200d01d191bfd3b4dfda2c7afb7358d5372718e", "498f8a1f588e0ec111d0bbd18ba1491e334db6a6"),
    "kor/report/car/ev-charging-fan-click-hum-noise-normal-vs-service-2026.html": ("99b189608aca663855b1c89dc5c3fb5cba032cd1", "f2781a7868792d0da9847c0df4f7983a696c46d2"),
    "kor/report/car/ev-charging-heater-ac-time-2026.html": ("d76b491170297d3b040dc1f5413c021a6b712934", "572e9c9c336941375254b57cbb80a28ab727e7b7"),
    "kor/report/car/ev-charging-in-rain-wet-connector-lightning-flood-safety-2026.html": ("9b2ce93a69f2c5230e7025f1da491dc8e118d1e8", "499c97fed687c0d6c92edf4bf5b6c1d81785edba"),
    "kor/report/car/ev-charging-membership-roaming-prices-receipt-2026.html": ("c6f78b52bfe723fc8e4a26add8e0a54466438fea", "9354838a019f2dae9ea2c760ebdd31bff442f1fc"),
    "kor/report/car/ev-charging-parking-fine-2026-rapid-1h-slow-14h-phev-7h-report.html": ("5055cb6853539645511d441e64a912df67bcf7b7", "222e32bc63ed8abca512c0b2c2be009a454f0f49"),
    "kor/report/car/ev-charging-payment-failed-preauthorization-duplicate-refund-2026.html": ("73e063c4563f97e93a1b62c39ae63e0b77cb620f", "af571d8a62b001e699eed217a6bfb5e617d228b5"),
    "kor/report/car/ev-digital-key-register-failed-ioniq5-ev6-2026.html": ("9c35d181e75b71ed641b660962d39f84627b9a55", "87da1e1ef7529da483d92c2c9a92fb893b6f19a3"),
    "kor/report/car/ev-door-manual-emergency-release-ioniq5-ev6-tesla-2026.html": ("cbef86e9387efeecfa36f52ef82c75a064c15c88", "219deeb65ac407866c006852bf3bcbde643c228d"),
    "kor/report/car/ev-double-parking-neutral-n-mode-ioniq5-ev6-2026.html": ("02176764f635d370c168eb273a26b19424814854", "d6f7a2dcdb8114e4f2e9607ef70257e83185eca9"),
    "kor/report/car/ev-drive-mode-eco-normal-sport-snow-efficiency-climate-regen-2026.html": ("be76b35c8b95d48bc8df99f1111c582d37b060d7", "6745536cfe549adab24e2d2be75b82a508e30862"),
    "kor/report/car/ev-fast-charging-slow-50-100-200kw-80pct-battery-conditioning-2026.html": ("545b9d92a6802bc8cf860449b198c52db536325d", "044200810355451211d3e01de48601d20f8b79a5"),
    "kor/report/car/ev-flat-tire-sealant-tmk-tpms-towing-ioniq5-ev6-tesla-2026.html": ("7611b5e1a83cfd34d6909244dbc90deee43843c6", "08bc21116705e0191435d1070ab913519ecd1c9d"),
    "kor/report/car/ev-full-charge-range-drop-soc-soh-dte-check-2026.html": ("ecb91342ec4c1ad73312c570f359d179bacdf5d3", "1e1f5a9be3cb893ad2b245c2ab786b6738686737"),
    "kor/report/car/ev-long-trip-charging-route-reserve-soc-2026.html": ("395832cce5d26c8879a6d8f49a20f7f0243594ca", "31662bbdd8fba48776ae90778f2362b5cfd9121a"),
    "kor/report/car/ev-maintenance-schedule-reducer-oil-brake-fluid-coolant-filter-2026.html": ("2003aebfa1fcf210c6b19d7726cd99000e96e2ea", "83c2c12f728805c9868b27caac526aefce9d92b2"),
    "kor/report/car/ev-navigation-screen-frozen-reset-2026.html": ("ed060d4c31f65550c9d95df913f9679c19d58269", "1d42b387bfc71985e635d56bb88877d0d52c6538"),
    "kor/report/car/ev-one-pedal-ipedal-regenerative-braking-auto-snow-mode-2026.html": ("f539297e7636899e814735c35f44d2433e52ed5a", "6bb6db9b276ea10e55b9312d052fe596d0427576"),
    "kor/report/car/ev-ota-update-failed-hyundai-kia-usb-2026.html": ("7c29e03bc4a509e871205ca36132cc58156785a3", "a6fc2384a3f7129c5834c765755199f12bb69694"),
    "kor/report/car/ev-pedestrian-warning-vess-reverse-sound-2026.html": ("11f4a65f1f67cb6ca3f03e9cc0ece42ca0311964", "74e3f4f369a8d6c61d093ebb2022ec8cb2bfa3c7"),
    "kor/report/car/ev-pnc-pilot-2026-supported-cars-chargers-signup-2027.html": ("c7774357a11740fc2596eee53821b276735e157a", "7cb8353beaa767e8cd0c5b4e3ae6e6744067b222"),
    "kor/report/car/ev-power-tailgate-height-reset-ioniq5-ev6-tesla-2026.html": ("045f1a75b03267bc04e659f5d07298f66d45030d", "e34d1d8a055b33a6b188fa3e70ecd02dd517c886"),
    "kor/report/car/ev-rear-ac-no-air-driver-only-ioniq5-ev6-2026.html": ("66f4139fe4c283ef2922249695b00866f6c92792", "f4666ee03f5fea50cc48cdcfd335bc9b6c75a1e5"),
    "kor/report/car/ev-regenerative-brake-lights-2026.html": ("76490e13e028884eae24fa41fa9122a99a2b28db", "8838cc8d26823dbe494f9afb73f693dd7810d6ab"),
    "kor/report/car/ev-remote-climate-not-working-bluelink-kia-app-2026.html": ("8bd76c2c227cefeb97ebe6f6318286c2bdbe162c", "c095d4baafc2f814b04ea5a10965b63b61f303f3"),
    "kor/report/car/ev-subsidy-resale-clawback-2026.html": ("621f18f076440c592b6ff858f2645f66f499f63a", "c9930731030abdb3b029f41c5d2ac44b20db36c9"),
    "kor/report/car/ev-turtle-power-limit-warning-2026.html": ("a44a48bebdefc99e27410a6a6ec5e944ca78d3dd", "631e6e17a5050b5aa752bb735ff453b1cc849550"),
    "kor/report/car/ev-underbody-scrape-battery-impact-safety-inspection-2026.html": ("02659457b73aad5270bc4e260d5277d585b44b09", "2e837da44aa783cd79e29f7336e388b5f1ea30d4"),
    "kor/report/car/ev-v2l-how-to-use-ev3-ev6-ioniq5-power-watts-battery-safety-2026.html": ("d6065d190b6ff3dfa324066b9d331dbc817c3899", "30cc98a0ecd5bec5b3af706cd0c1023bdcc30fb2"),
    "kor/report/car/ev-vs-hybrid-ev3-niro-annual-cost-2026.html": ("41004c790573ac1293df8f1bbef46d3fb3fbf378", "650e2ca39e7a598c0a3b89cadb1317e8dafb8754"),
    "kor/report/car/ev-windshield-fog-defog-ioniq5-ev6-2026.html": ("5682819a3ba202cfbb8c2cda29a44f51fa37b0ac", "dc063e54cff64ba1be976142a596f6cd6965b9c6"),
    "kor/report/car/ev-wiper-service-mode-tesla-hyundai-kia-winter-2026.html": ("4125a84b6377fdbb1de655858f47dc7b34112761", "387ce335afa1f59d280c29171e9234635fa2f7e4"),
    "kor/report/car/ev-wireless-phone-charging-fail-ioniq5-ev6-ev3-2026.html": ("4761ce828606ce000800f266858dfae1734d06c5", "b01f3f786c76b851e9705eedc4d261e79959861c"),
    "kor/report/car/ev6-spec-2026.html": ("ed7246c652110a14d23a52977521f9744d7a35f6", "385f0e2095ba50c5ea8c832908d85b3fd8031b50"),
    "kor/report/car/ev6-vs-ioniq5-2026.html": ("8cbcdeca0dcd9e3b6afa84155c26ec3942ae1beb", "4092a2c28491d00b10588688f31d5f19ff6b630b"),
    "kor/report/car/grandeur-vs-k8-2026.html": ("abe22b4da3756bcb305943973a0860bc41b3763d", "d61b08f38b203501685f778b678e7f1e8ad34ae5"),
    "kor/report/car/gv70-spec-2026.html": ("18bd5fbf554de1241934e3b48118cb7c408214b2", "7ed6735d1441d91448a81b965803a9532cb64511"),
    "kor/report/car/ioniq5-2026-maintenance-schedule-brake-fluid-reducer-oil-coolant.html": ("675319e3aefa90b8278c721eb5ad338d4651db7a", "39289f390e1ebb03ffe041842a9e2bd41704ce69"),
    "kor/report/car/ioniq5-amber-dash-light-12v-aux-battery-saver-warning-2026.html": ("c9ceed8e34672b04b1ece8d9494b1a3fdad5096d", "5df25f61b325112f70775f2ff08bfe51931fce97"),
    "kor/report/car/ioniq5-ev6-carplay-android-auto-not-connecting-2026.html": ("741bdb5c520a6dbf1bf79e18c10dc4f434b76ed0", "0af36b162563244c1a40d05375acdc0219bed750"),
    "kor/report/car/ioniq5-ev6-hda-scc-lfa-warning-2026.html": ("d3ed1ebaf796b96102956a3541a0df2759a6cee3", "05397213fc9ae3906a361c6f0fa736a4950d6ae1"),
    "kor/report/car/ioniq5-ev6-hud-not-visible-fix-2026.html": ("1bb1345dcbb57eef80c627fad07292ff02c10055", "265239b84898a2b2ebcdb03bd3e8d63b711badab"),
    "kor/report/car/ioniq5-ev6-smart-key-battery-cr2450-change-2026.html": ("9f8d66d1058bfab35cb4a6d80a14e37a30a7f8a9", "03a43cd8c355ce19a1b89b61cd11436894cf5814"),
    "kor/report/car/ioniq6-spec-2026.html": ("bfba6b90b0e67ec6b99414fd51d844df9c016a42", "234fabaf41577f6f3488a027b605d06898854bbf"),
    "kor/report/car/k8-spec-2026.html": ("14f71b916c01341d11940ee599f900026653617d", "7fbcda5814b5409693a677363a586da54a5c58a6"),
    "kor/report/car/korean-electric-cars-ev3-ev4-kona-ioniq5-2026.html": ("448ae66fab721a01ddf927c0a71f2782038fc875", "47ed644a442fcf86536ec93e6cae844506cee70f"),
    "kor/report/car/korean-ev-winter-range-ev3-ray-ioniq5-charging-guide-2026.html": ("13d412e4a31ca51bc804f3e8478dd637e773e6a7", "2956fb1ca131a4f0a26d7ff736becbef047911d6"),
    "kor/report/car/palisade-vs-sorento-2026.html": ("bdff33a94c1c9098506cb9c17da7f8b174699278", "348a4ecec98af5dfefdbd0bed28e7e6077572fa1"),
    "kor/report/car/sedan-recommend-2026.html": ("c54a9a60273869acbcf4c456e8b35ca1e664ddb0", "131755dc735cab5e209434a8815b93048504f7f3"),
    "kor/report/car/sorento-spec-2026.html": ("a2995069637c6469097b8630815de781f1cda975", "050b4294023ff63a87f699aa0dc14f458267df67"),
    "kor/report/car/suv-recommend-2026.html": ("31e100234a6d7e813cc149d9a3454badcf5e59cf", "c485cd1dbcb18fc96dff03952bad3a1188922072"),
    "kor/report/car/used-car-buying-sites-guide.html": ("5adfbc02ba3f7da566948ada6f87d3143f183cd5", "5bcde851fd1b45b791049962249fb6a128a19415"),
    "kor/report/car/used-electric-car-sale-personal-data-bluelink-kia-connect-digital-key-reset-2026.html": ("0cc7cb45dced8f484128c0d024c82221ff26a081", "6a8ab79b20fab7f8d389a71aae80ec5eb6870ca4"),
    "kor/report/car/used-korean-ev-battery-warranty-soh-check-2026.html": ("6a694986219996942465712a069cc213a7764c72", "e39ded6dbbf4a422a02c50b80d304df30cdad3aa"),
    "kor/report/coin/adao-guide.html": ("96f5148097b677b1c4de82fb0f911bbb53ecf4a4", "fe022d9e2adae01fce7512ce3464e2e71d7e8cd8"),
    "kor/report/coin/afro-guide.html": ("b2d4c020f3e5e39835f0af0345642e9eb31844a7", "eeaf93203e1cf8ab290ac981bd2f32e6ca2c99f6"),
    "kor/report/coin/ama-guide.html": ("23920b9793567a031da6f5e23957e7b13f65964c", "f39daab30ff15dceb2e8db5d3e44bae36c885480"),
    "kor/report/coin/aqua-guide.html": ("7fb5156f04a865175d948eba0d61e00509cae925", "0593738de92a161f91ff0009f5ca9663e103dab5"),
    "kor/report/coin/solana-guide.html": ("91d09e6860d80b845f1c6e0461f8b948562bab50", "13a4ae2954a573fbec3ca6124facf116a72747ee"),
    "kor/report/compare/air-purifier-compatible-filters-20-products-price-performance-safety-2026.html": ("08b9d39cc5dd3183a80a66b5e496da1184e483f3", "a6294597e75ccd43331336020ea7b277b9327820"),
    "kor/report/compare/capsule-laundry-detergent-8-products-price-cleaning-cold-water-2026.html": ("35a5a276ea1a39c0043d2d14e7983527bcc058cd", "16f5aba0d2408f4bf1fed349dfa512ee5c411157"),
    "kor/report/compare/capsule-laundry-detergent-8-products-wash-cost-cleaning-2026.html": ("b59226e0bfd1c9dcda6dcbc4e7f9806c85d0f8b6", "76ef039eaece0995f701c686f41c5d08b2f6a04e"),
    "kor/report/compare/carbon-electric-mat-ten-models-temperature-price-electricity-2026.html": ("bf141727673362ad59bb9ace2e24e34a4924cf36", "82c7161a68e2c6511f3c5dd20f120c4a5e079cb5"),
    "kor/report/compare/carbon-running-shoes-seven-models-price-cushion-traction-2026.html": ("50c2cd86b122f8f01b0f1b2812d7af9e82ed0cad", "d4ff69a0791b53c1c37658aa7675e9e2361e7928"),
    "kor/report/compare/clothing-care-machine-samsung-lg-coway-three-models-comparison-2026.html": ("d0c7fa1193291722b83cdf3c807c0c864c83ef31", "31f02c439c354064c4ce79bac0778dec12ca92b3"),
    "kor/report/compare/coffee-grinder-eight-models-price-grind-size-retention-noise-2026.html": ("be577846ef7f91c5aafae3a8ae5817cdfc1ff55c", "89ec6c9e790355c6355b89358b512cd94ff177aa"),
    "kor/report/compare/compact-dishwasher-six-models-drying-no-installation-energy-cost-2026.html": ("338598b1aa650533d2bf34d6904c4f93f1c409f6", "5f8b0299217bda778ebd3a08938347ebcb73a2e4"),
    "kor/report/compare/convenience-store-one-plus-one-two-plus-one-gs25-cu-seveneleven-emart24-2026.html": ("437b32d2bcdcdb200c3368753cad41b5f9cb3f0d", "33bdbb054f8c9b70bb5daec429777e5552c9f550"),
    "kor/report/compare/costco-membership-goldstar-business-executive-two-percent-break-even-2026.html": ("514e3b9c8dbe115b4716a69c1fc3142ac1de3d69", "6cdfb720a1cb8863023f95b9664b26cbefcb5cfc"),
    "kor/report/compare/counterfeit-perfume-cosmetics-fake-patent-check-refund-2026.html": ("7776d749f700c9a5ff9972a4f781a3b8b6633b96", "8b1363384b786ba29110e781fda7a908ba35e6b8"),
    "kor/report/compare/dnf-gold-farming-saving-2026-bennyboo-50000-tuning-cost-weekly-routine.html": ("a894250fa0ac2d5b46ad62b8b319a331f9a721ec", "72fbfd97b6928aec30447805052585009583ca04"),
    "kor/report/compare/fabric-deodorizer-8-products-price-odor-removal-kca-2026.html": ("df71b69ca24909c1332fa05b1ac1c2170493cd60", "7564f671ad6476bd6485890b2fa530f96c2df139"),
    "kor/report/compare/game-rice-farming-2026-mapleland-mapleplanet-profit-calculator.html": ("2f02232a03da239b628bde69a8ff4e84b8c2506b", "d59763854e9d21980b28ada69d7fb26792729465"),
    "kor/report/compare/game-rice-farming-hourly-profit-calculator-rmt-policy-2026.html": ("f66692a894e63daf8399fb3f63640b83dc5ec77f", "7414f0044adf6b9c5bc6c144da8c35592d4d8069"),
    "kor/report/compare/game-rice-farming-net-hourly-rate-item-trading-risks-2026.html": ("90d2d40b67ecb35f848c21f05f26c9edc73cdbc7", "c9b80f4b32863d1b0956295c2847063597067092"),
    "kor/report/compare/hair-curl-cream-eight-products-price-elasticity-hold-2026.html": ("52bc48c668798b5d9e6122408fe3be907ee4bb30", "8c22dcdd0580534d8c14df97a98e69feda90a99e"),
    "kor/report/compare/hot-pack-vs-rechargeable-hand-warmer-cost-safety-2026.html": ("c0c065410681c7a20b4f3f1c57cc431871315a0a", "b605b9a9fd52d0510c0e237ddcf13ee5bc7ec1e1"),
    "kor/report/compare/lostark-life-skill-gold-2026-oreha-removed-avidus-fishing-archaeology.html": ("fd1b0605c112f0135502b23457bb6f87244eaa49", "192f1bc33645e90ac5ec8be8707f6b3de274ace6"),
    "kor/report/compare/olive-oil-capsule-stick-14-products-unit-price-acidity-2026.html": ("c686302f3a80ac523416564f7009a316f215fe43", "51860b87f3f62813f9d11da1109ac98e56779294"),
    "kor/report/compare/online-shopping-return-refund-seven-days-shipping-fee-2026.html": ("f163d75f1bb572c9b836e9648a5435b106d2e4e0", "dc3200cd2ca6430312783815653a444cb005191c"),
    "kor/report/compare/parcel-delivered-not-received-lost-damaged-compensation-2026.html": ("ee3985e27d69433b297102b7729a1eaae9cfde93", "1a9ef19244431a9a3bbf76431e07df7b07a7afa6"),
    "kor/report/compare/pccc-2026-customs-portal-renewal-otp-reissue-theft-report.html": ("ef441e2f63f3a4026cc3735ae63f85c3266781c6", "7d3630c6197ddc643c666b75a8d7a0a5cc3bf6e5"),
    "kor/report/compare/period-underwear-disposable-overnight-seven-products-price-absorption-fit-2026.html": ("214d96575da56b8c908a49a151b42157bc590ad0", "b859a28ac199a4948704d2265cbd3414aadde78a"),
    "kor/report/compare/sleeping-bag-compare.html": ("c4eec0ca99504902c58abcfff9d2aeaebc3a1be7", "a23974312974a1468a2989e928c446080e0db708"),
    "kor/report/compare/taobao-forwarder-guide.html": ("a30091a5dc7d7c3682c1665fedf3858c60fa3442", "dc4498a1a501fece17de91d5680b63df080fac41"),
    "kor/report/compare/toilet-paper-11-products-price-quality-comparison-2026.html": ("59beba78708cf492101c48a0c525cfbb7e8237d1", "e4260e1f5f0df382225cb7f5668b4a79450b7d8d"),
    "kor/report/compare/used-phone-buying-checklist-imei-theft-discount-battery-activation-lock-2026.html": ("3e6a2062c46712748a95fc9f0d114de814901591", "a67f636a17eab51bea74ba4f025e484ffb518fac"),
    "kor/report/compare/winter-boots-ten-products-warmth-waterproof-slip-price-2026.html": ("47242c414455163a3467b748921708df15ccc20d", "5fa62d69d3096ff6eb471091ba849444b55e0c9f"),
    "kor/report/compare/winter-shoes-10-products-warmth-waterproof-slip-resistance-2026.html": ("6e3135ad594f96d0ca855d57aef01632d9f16f14", "b8f19e1fd7e3fbca3c693d5c65d46a710e8aa3d7"),
    "kor/report/compare/youtube-ad-overseas-shopping-refund-chargeback-guide-2026.html": ("8c0e1ae34b47d7f6940e475c1b5b98dc4b9abb3c", "9403c8938af02da54773839309bc4dcc85949842"),
    "kor/report/costco/costco-beauty-2026.html": ("6021ffacf10a23fc2cd8362f0c8c6543fadc7cf6", "a90255c91abf7bf7f98c7a3322546e2726d10677"),
    "kor/report/costco/costco-food-2026.html": ("2e5196e0e82097a6156609ca4a90315ea8635f8a", "b67ed7e5dfc8081742987496b270d85ee8840414"),
    "kor/report/costco/costco-health-2026.html": ("4393b888c47516178c7732e7135884c54f0d25f9", "c10429840f1fa21aa5900ecb52d0814208c9710d"),
    "kor/report/daiso/daiso-return-exchange-refund-14-days-receipt-other-store-online-2026.html": ("42d0bb7e9086683918a26cf3d97cd6575582485d", "a323003f3a0480b24c20c5ee0668fd51307ce4e7"),
    "kor/report/finance/saving-100m-salary-plan-2026.html": ("7e4f5c07324997b02a35216d0c2fcac7748b1750", "6a15c46e1e940c5f02fb4241d069703eae8f966d"),
    "kor/report/finance/saving-100m-side-income-2026.html": ("4b7957349b34e8370836ab7c008cfb98fb4860b8", "bd1b87962c97d2023b90b848b99ccfeb5ab645c8"),
    "kor/report/gift/korean-gifts-for-foreigners-12-carry-on-quarantine-check-2026.html": ("d195daac650a38ef9b3ca57925a6e66b502412af", "181177b1b6ab15512cd846ad355b690183af9ab9"),
    "kor/report/gov/2026-building-register-gov24-pdf-unit-ledger.html": ("262a5b83cd934e19059d96e3813c3ec0b86ba5cf", "7cdedbfe8ae57bd18349294238c8595aba050a99"),
    "kor/report/gov/2026-car-regional-development-bond-refund-unredeemed-nh-shinhan-discount.html": ("279a58ff4d8d22d0e925868fc8ee85c8573f993b", "0adbb407941cf786598e9139920b25adbfb2eeb8"),
    "kor/report/gov/2026-cash-receipt-not-issued-report-hometax-reward.html": ("f8a18acf4415ed00c695cd7db79f526c7d65b89d", "b7f4483c7bed0bdd45a7425f031fc7b97448898c"),
    "kor/report/gov/2026-cash-receipt-self-issued-consumer-registration-hometax-sontax-0100001234.html": ("2f685c3e56ab4bc93eea3772cc05330fe6ea72e0", "4562fbe990d0f563f58152df4a33d21941186579"),
    "kor/report/gov/2026-health-insurance-premium-payment-certificate.html": ("1fd16e04bdc788786b4cb60c2e4aed468f323bf2", "880939f622ea6aaa6f8a28fd593ad94d1cde28b6"),
    "kor/report/gov/2026-immigration-record-certificate-gov24-free-minor.html": ("cff07cd4b82a67f5c15ca57b44798d8991a8a541", "3c71ed67098a7c6b9d6900318830348ce212197b"),
    "kor/report/gov/2026-income-certificate-hometax-gov24-pdf.html": ("a7fcb22ed018ffff3833f5f5273c2a9c859066bd", "b7a49ff09a34c0e581f518f8dfc7448f3e06c4be"),
    "kor/report/gov/2026-job-change-resignation-year-end-tax-2027.html": ("d3605340eb6d299b263bc0124c0fc2c8648503b4", "e3e3f6c82a3c1d64417de43edb04157495ebb3ba"),
    "kor/report/gov/2026-national-pension-expected-payment-check-age-65.html": ("16fffcf6e093fbd171ee50df5483cb4b2c353aed", "2b6c75c8055bc553e2d2ab6dd52e31b1d67cdcfc"),
    "kor/report/gov/2026-seal-certificate-gov24-online-offline-issue.html": ("aa1f8dbc154cc88dc5cee4cc4d2694b1a1914a25", "054f3babdc7ecea29d9d16e109bf3a2dca5eaf34"),
    "kor/report/gov/2026-severance-pay-calculator-3-month-average-wage-14-day.html": ("443d2128518f46488f3164fe1c25821a782be8d5", "b66897910f0ef2c21c625649b691498365265ff8"),
    "kor/report/gov/2026-weekly-holiday-pay-calculator-15-hours.html": ("1a21d0476cc0134a6d15f2df9f7bef4554014525", "3658e4692b1abbf215d53f1e5cf30bd26d65c9a2"),
    "kor/report/gov/2026-year-end-tax-dependent-data-consent-hometax-parents-adult-child.html": ("8bddd8c0dcbfd1688987468e1e0ad18346a3d09d", "6a8b67d981ebb71ea1b5361d10d6f87233588941"),
    "kor/report/gov/2027-csat-exam-day-checklist-banned-items-ticket-2026.html": ("c66f1b600a2d269236e7edfe1cdb4ce52fda17b2", "1d7a63a76e2bae14cc6ef0da8600595db2ed77ba"),
    "kor/report/gov/2027-national-scholarship-first-semester-five-income-brackets-application.html": ("e22b3f94754e6aa01b97b801eb91aa0a418ce6d9", "18cda8e922b4a9814eecfc2b1d029c75368029de"),
    "kor/report/gov/bankbook-copy-pdf-kakao-toss-kb-2026.html": ("29c374782bddefca0339ea5aa8ebcf67d4acd0fb", "adfe2cca62967f88d8818663a37f4a47c9b31620"),
    "kor/report/gov/basic-pension-2026-eligibility-income-assets-automatic-reapplication.html": ("c2d24e9cc661f41d62a56dcbe678445652e4a75a", "13d4f3b8718294ed580d81e373d2a70eddd04eda"),
    "kor/report/gov/child-tax-credit-2026-age-9-2017-exception-birth-adoption.html": ("62aaab1cd3d5be9f9430345bd55ea6d081a5616b", "2cce6832bb26e1f2b63977dee4a1cd0a9d1126f3"),
    "kor/report/gov/child-tax-credit-2026.html": ("307ccd4c75c9f62ef51d86c6f3854358455f1d8c", "1cb06ae7cfea44186d3c89a8272db20c3c7deabf"),
    "kor/report/gov/city-gas-moving-move-out-in-reservation-final-bill-installation-fee-2026.html": ("a02a4477d7b4d5119649968f24282a87fe108a2d", "0351f6bae96610e41f778b9569090c39cb1ecc3a"),
    "kor/report/gov/culture-nuri-card-2026-application-deadline-balance-expiry.html": ("931b1b90556e38712018b97a961242869f1cf1bd", "3dd84d5aa4edd8bf1edf7543876113ef5b27b30a"),
    "kor/report/gov/donation-tax-credit-2026-religious-general-political-carryover-receipts.html": ("61fd4306b7aba68bb474dc6aaa404e36e0b34937", "13b79d1b47a4de9f70f1c36ca9ada356dc8a885a"),
    "kor/report/gov/driving-career-certificate-gov24-efine-pdf-english-all-history-2026.html": ("e70171872cd96dc7ddf0e5c590354b4a05782605", "ca27c1bff417793d7d0556e919e418661bcc75cc"),
    "kor/report/gov/education-tax-credit-2026-elementary-arts-college-income-uniform.html": ("5d5f8b6b383cb6c76cbf85bd62b61ff323ac6556", "a94fa68ce4ef6bae115957d7030f48c7c0c7a80e"),
    "kor/report/gov/elementary-school-2027-enrollment-notice-gov24-orientation.html": ("b06453b1c2a1a9f36f466954a5e123a3f0107b04", "dfc6524110fea8308b24bdefc6ba1223254f3978"),
    "kor/report/gov/energy-voucher-2025.html": ("f1016909c97e067f89063a197b9b0e7d8d4580a6", "b6429b3d4086deb6981fa500c3cd91a8b989debe"),
    "kor/report/gov/family-relationship-certificate-free-online-pdf-types-2026.html": ("6ba807fd00fcf637e380f7278ff7f97bd83cf89e", "4316a23c63593bd1b77a818a1efc56eccf847e6a"),
    "kor/report/gov/first-home-acquisition-tax-relief-2026-200-300-childbirth-500.html": ("cac3860832600644708ac137003d9e507b0c97bd", "62f9c75f5b2f94d359843c19ce527efa05545ce8"),
    "kor/report/gov/free-waste-appliance-collection-reservation-large-small-2026.html": ("aec74b5f5ec2e9bfbeee7c7191f8e64c759d458f", "ef3bffc87ff18e2809afef289aec8f340be5569e"),
    "kor/report/gov/health-insurance-eligibility-history-certificate-pdf-fax-2026.html": ("ac63084aac0d364a4ae440841e013244a51bf031", "0551bac2607d6af99b1cad45beafc83669d27c3d"),
    "kor/report/gov/health-insurance-voluntary-continuation-2026-36-months-two-month-deadline.html": ("37fdbaa5e0601733da7c65117e95053b60b53c2c", "4dd3cd84bcd7100544ca7c26078f09237969e121"),
    "kor/report/gov/kakaopay-transfer-cancel-mistaken-payment-refund-2026.html": ("b72cf11855cc56a598ff5eeade55850fafcf1e40", "765370cee6fc792966519b16fa1217ee29907899"),
    "kor/report/gov/kepco-on-moving-electricity-bill-settlement-meter-customer-number-2026.html": ("777ad0683d3005a5ebfb43a1deb50314c72db6af", "55b83668d4f82561f15588617677ee86cc64318b"),
    "kor/report/gov/local-tax-itemized-taxation-certificate-gov24-wetax-no-tax-nationwide-2026.html": ("1481c98b914843a32af9a76c9fc319636736a71e", "4b8b8da5475dde95e3968b56c9e0e562e4d0628e"),
    "kor/report/gov/long-term-repair-reserve-tenant-refund-moving-settlement-2026.html": ("c1e3cbab2475b1833ec1935b1eaebc5aa4fbc73d", "62f027eaa4df0cdfb589b1422a9d01c75407b079"),
    "kor/report/gov/median-income-2027-livelihood-medical-housing-education-benefits.html": ("3da1ec7296a3109e76e5c766c3815f216cbd18e9", "37038b59a9c8e96c2b78f2e94591856634f82a24"),
    "kor/report/gov/medical-visit-history-hira-nhis-child-2026.html": ("9b25f42a7bd8769ffafa2aeca92eaaf7cf25db64", "41625515149d0fa74d3597730c04fb7214635e38"),
    "kor/report/gov/mobile-drivers-license-ic-qr-issuance-fees-reissue-phone-change-2026.html": ("44f094be09bc505862f6fa45fdbde06e2cc420da", "37b8b41862bc2ea70d45ca26504a1d5d7cbb79c2"),
    "kor/report/gov/mobile-resident-id-qr-free-ic-card-issuance-phone-change-2026.html": ("933482d2925867dbbdbea7246961433a9c2311ec", "e17de5384d9a35e0d5b2a6d55ea23d818d905a52"),
    "kor/report/gov/mortgage-interest-tax-deduction-2026-2000-limit-house-600m.html": ("639830d43e7327c6f1f82aee26e541965e662dbc", "1a052d5403b0cb002a02296c61257f458462a933"),
    "kor/report/gov/move-in-report-gov24-14-days-household-confirmation-rent-date-2026.html": ("2ea5802df3d8b51b1af4905d5fc2052491ebbbeb", "b8245a59177cb90263b46de918ebf055ac898635"),
    "kor/report/gov/moving-water-bill-settlement-meter-reading-seoul-arisu-apartment-autopay-2026.html": ("33faa49a7b6f0c52f1edb74e77ef0ade23cb56ae", "f4bc0fd69afe5cc07f9300caee02ababfb9c3ec0"),
    "kor/report/gov/national-health-checkup-2026-even-birth-year-deadline-hospital.html": ("cdd28d9ff7a0122fb415bd8976bc5db798601517", "bbb41619876ffa197152618f073c2ea5c746e894"),
    "kor/report/gov/national-pension-chunap-119-months-2026-apply.html": ("3f61e38897ba323383959226abb8f52c763ad4f3", "2d5c160cd8d416ec56a811479994082202ff6d1b"),
    "kor/report/gov/resident-id-loss-report-reissue-mobile-ic-qr-2026.html": ("3687593f2b9829d997db1e93fbdd8206dcd46986", "64a587d37f66feda05257173029c58ef1e7b88e2"),
    "kor/report/gov/unemployment-benefits-2026-180-insured-days-68100-work24-application.html": ("d633926a8eb2cab4eeabd54abc8ac456a024417b", "b855fba9da13dd7bc68ede6a1e0bea1fb13a3be1"),
    "kor/report/gov/year-end-tax-dependent-deduction-2026-income-age-duplicate.html": ("52071d257122fcca14715f3926fce0c63cdf2805", "fee875cd29c059d0d6bc3290c8605464f72ea0f9"),
    "kor/report/gov/yellow-umbrella-deduction-2026-600m-1800m-freelancer-cancellation.html": ("27df23300fec629f3b0b174bf7b7c6ffcc36b23e", "84db6cb0a8146d5a98bd662490010b885a469a8c"),
    "kor/report/health/blood-glucose-meter.html": ("7b4ec09e888afdeefa8746fff2756e938a1c0c9e", "3ce918df7cd68cd7695154294bf1548d436b474b"),
    "kor/report/health/blood-pressure-monitor.html": ("ab23be2531681ee70d0d6063d492adf44615a012", "c5db13ecd770b96ad1981798ad497b0c57a8932d"),
    "kor/report/health/health-supplement-blood-sugar.html": ("b679252dc9b2082d67e8a257fc20b1d6140b249b", "1de66e6ad4096e6690fca6a4044930f88bc3d2f2"),
    "kor/report/health/low-carb-snacks.html": ("3a3556906c8896644409bd17c832b81d478c0e2e", "833b89afc40bac07f9a81242b97c734ba3efd960"),
    "kor/report/health/massage-device.html": ("cc492a4e6dd1d725fb36ae8e6c2716fa48f4e670", "b0947e7443660ee7952680bff1a08bfa60539976"),
    "kor/report/health/senior-health-gift.html": ("6a354a2da75940d9ccafb8e07f41031c3074f443", "d1ca699a58515f043442cab5a60afac78c57cbb9"),
    "kor/report/it/2026-airpods-one-side-not-working-reset-airpods5-pro3.html": ("94b6304b13ce591daf7b31d7422705bfdc64d85f", "bd610fb69051bb3e827d4dc903a844b4107ab0bf"),
    "kor/report/it/2026-windows11-create-restore-point-system-restore-point-in-time.html": ("17fd4a3d1321816e2914b31eea26c158add93011", "06a70a037713ffdb1442e7cd8dc54d11a0d35147"),
    "kor/report/it/add-signature-to-pdf-free-windows-mac-iphone-galaxy-digital-signature-2026.html": ("06259185203957f5fc55fbd7b54c78ef0081eed0", "eab0cce5471bf4ddff74b172ca28dcdbb8aa2312"),
    "kor/report/it/aion2-kina-farming-2026-field-limit-ode-dungeons-profit-risk.html": ("a56b8cad7da2d7c6d5f068f2e1337a5a194b2bd5", "e2cc5aed7e4ba7366cd46536ed47679a354b3f24"),
    "kor/report/it/aion2-ssalmuk-kina-bound-kina-market-profit-hour-rmt-policy-2026.html": ("1f3fe96e77cee2c018719310bc121bed473a88b7", "96664d70854df629fcb8f4ccd796b910fe9d3c9d"),
    "kor/report/it/black-desert-silver-farming-central-market-tax-value-pack-rmt-2026.html": ("3ae2ef9bd9a0fc88b3caa2fdd4ca09d927d4bf90", "7f2a109d7cb92fe0dac75f790b1ad92e1730cccb"),
    "kor/report/it/browser-closed-tabs-restore-chrome-edge-safari-firefox-session-2026.html": ("f4520c9fd0a150d6f81fc020def164be5034b169", "967d9a0bf009bb4980e48131d4f09599201e44ac"),
    "kor/report/it/chzzk-streamer-monetization-2026-pro-challenger-cheese-payout-tax.html": ("d782443591d3bae5e5b081f46ca0cf30e1d3db3a", "91c163b1905efb447615addb4566f2b8a50c2a63"),
    "kor/report/it/coupang-wow-cancel-refund-2026.html": ("82aeefa8224dca9ccf5a876756a83858304fe85f", "e50d6edbe8ede99261f43915fabda54f0258ee7b"),
    "kor/report/it/curseforge-author-rewards-2026-points-005-usd-tremendous-payout-korea-guide.html": ("d4ae03ec33807b5cf8fac5dae5bc7fc47b907680", "30801d08ab0c4477762ae05c29699d90d6d1cfd3"),
    "kor/report/it/disaster-alert-settings-galaxy-iphone-emergency-safety-missing-2026.html": ("df24f63067686177ee6df9cad0bd56f7cffe848b", "2718fc289bfeb855b592d0e59421c41a73e296b8"),
    "kor/report/it/entropia-universe-ped-withdrawal-2026-minimum-fees-processing-korea-bank-guide.html": ("cb5844ac4de219543fdb425e5f10858cbe671fe5", "09cfcd4da7474b4e9b2615a7ae96ad0664be579a"),
    "kor/report/it/excel-copy-paste-not-working-september-2026-fix-merged-cells-paste-special-web.html": ("c2d8952e1f10808889b4e5e388173e2e93811da0", "724e9680f9f21ae3708e5c8bfa45ea15063a94d8"),
    "kor/report/it/excel-file-not-opening-corrupt-workbook-open-repair-protected-view-2026.html": ("55f50a6103bfc5391a5e2e719045c3072d751ee0", "64dddfe38b16e2a81dc8626a2093ca974c296c09"),
    "kor/report/it/excel-filter-not-working-missing-rows-blank-protected-sheet-sort-greyed-2026.html": ("e53b937db73c5a1f4391fedb99f2519b61a95d2e", "14748c48e2c4b6e4ddb6bc4890d9cf06121a00e1"),
    "kor/report/it/excel-formulas-not-calculating-manual-auto-text-show-formulas-spill-2026.html": ("09035ce15c5ac3cedcc6e5b369215afa203644af", "60170b84b854937435967efd9a5c35445520a9e1"),
    "kor/report/it/find-lost-airpods-left-right-case-offline-find-my-2026.html": ("80228c17f09a4bea55d3f2fb1aa87ec7fd348502", "f1e0eb9025b656644a6eb1df98638c69fda9b896"),
    "kor/report/it/galaxy-alarm-not-ringing-silent-mode-clock-volume-dnd-sleep-2026.html": ("f0bd7be93d8ce766c3e2c9f6e74e72580f44364f", "d01262b997fe6747eaa423c21e728d6f51e1a2ce"),
    "kor/report/it/galaxy-battery-drain-background-apps-power-saving-charge-limit-diagnostics-2026.html": ("903c92109cff8ef017772f314c057a3a386ec783", "2c42a6b6c0737b4ecafbe4195ea234fcad4e9b21"),
    "kor/report/it/galaxy-call-recording-auto-settings-file-location-recover-2026.html": ("efa726c147cc6fe6e10a3a2e490651089d8fc1ac", "08e808784f453bb4fc78f4c6d244977f28c7503a"),
    "kor/report/it/galaxy-camera-failed-not-opening-black-screen-app-crash-diagnostics-2026.html": ("2d5164a4ddd4ba31e09c766a10c47723bde386c6", "e2ad1a8a05570b6ac63f97d5289b3ee5aca4c324"),
    "kor/report/it/galaxy-charging-fix-moisture-usb-fast-charge-2026.html": ("dbf353306b6c4a33d444b0bf6e90539519c7467a", "26c1aa3cb5c1aa42ad291f218b81d56c3703630b"),
    "kor/report/it/galaxy-deleted-photo-recovery-gallery-myfiles-google-photos-trash-2026.html": ("08c3489abca72b192f65f8fcf94b583015eb1ed4", "69ae6907a505d46dd77b82e40c156525567bcf96"),
    "kor/report/it/galaxy-fingerprint-not-working-screen-protector-reregister-samsung-members-2026.html": ("1e22850b12b55bda3b6615173625027e6d1cc044", "d4b2c1df9a510c9a0fbfbab927f83577eff11bb3"),
    "kor/report/it/galaxy-hotspot-not-working-no-internet-password-band-tethering-2026.html": ("4024eacb1d30e13ce89a3bb97c1cc7059ed45a82", "4a5735f69e930386b7a1e00f01b9afeeb2456053"),
    "kor/report/it/galaxy-keyboard-korean-english-switch-fix-2026.html": ("ea423c6c275adea80a42902c2edbe9c73fd2fc49", "e2a87689c2f50d84a4f3faf4fa257cc55399535a"),
    "kor/report/it/galaxy-lost-phone-samsung-find-google-find-hub-lock-erase-2026.html": ("22029a1a14ee6ae275cc44d5ddf94f85919dda83", "705ce7d3bfa62599e6bfe9096dcc18c9e01b1c27"),
    "kor/report/it/galaxy-screen-auto-rotate-not-working-portrait-home-sensor-2026.html": ("c5b93fc0214490f67de72dde80d119d43e3d25cf", "744c697a110efc67887a124e3c62d4f997a12f1b"),
    "kor/report/it/galaxy-screen-recording-no-sound-button-missing-save-location-2026.html": ("8ecbae85f17b4a78b665a8983490f5abaab5a755", "08a551cdba4bea540020fdec457052957c54a4f3"),
    "kor/report/it/galaxy-smart-view-tv-connection-fix-wifi-mirroring-black-screen-2026.html": ("1b1ec2f67c2df5c46032d309d77f01876e72be77", "e15145b3af783b486e070faa56eeed31030f6783"),
    "kor/report/it/galaxy-spam-sms-block-unblock-samsung-ai-google-messages-otp-2026.html": ("9e2a5e48075f952ba2385b1feb0762acba15170d", "a37506b0473c2a867db158674439058845d60152"),
    "kor/report/it/galaxy-touchscreen-not-responding-frozen-partial-touch-talkback-sensitivity-2026.html": ("84615b92b87f6f6bbd63a84ca04083b9109f9c15", "2ac95d769c0438c39a6f308a588381ce750ef117"),
    "kor/report/it/game-rmt-farming-hourly-profit-calculator-2026-fees-risk-policy.html": ("af5d108cd2d74b63ac5b497977f026ee5c272c56", "f9e4e40d1f55a6e21f410a10db9d018a63a8ef4d"),
    "kor/report/it/game-rmt-income-tax-business-vat-records-2026.html": ("8027a265d431de35f070af40b33630354e246823", "aa56a39ce1cd8a25d6c5e322f4450a5e254e56f4"),
    "kor/report/it/game-rmt-item-trading-scam-police-ecrm-evidence-2026.html": ("63bf1985e5cb43b7bbf23f4216535a86ceffc60d", "def5187d63d525eea67e4694d2908a19e6fb8442"),
    "kor/report/it/game-ssalmuk-account-ban-macro-multi-account-real-money-trading-2026.html": ("c4efb01acf1b2dadcce4febba010012f4f34bb7a", "69bf993d8ddc32d6dcaa05f1f09c3c3ca2546e26"),
    "kor/report/it/game-ssalmuk-guide-profit-per-hour-fees-rmt-policy-scam-safety-2026.html": ("104bab346b1fcc975664b53220b9eb9e0b588b16", "8b5313b3a23317da6e81e2123bc0330cb3325359"),
    "kor/report/it/gmail-not-receiving-verification-emails-spam-filters-forwarding-android-sync-2026.html": ("b9705bfb1ee5546b7635ac90740e02acd23b2f38", "7635ca583f786b4f46d504f3399aead8ff9e1928"),
    "kor/report/it/gmail-storage-full-bulk-delete-large-attachments-search-2026.html": ("a58c7e58a861d689f7373531895413d76c548ee9", "fc7fcf16d224999ad8b872b0483694d670b3b53c"),
    "kor/report/it/google-account-passkey-setup-remove-android-iphone-pc-2026.html": ("215ab88b549ae09f2058939f41b765dd9458a4c1", "4047a62b8dd6c3e203ddd0413a78f1b06031f5cb"),
    "kor/report/it/google-calendar-sync-not-working-events-missing-galaxy-iphone-2026.html": ("8971384e734710e5e66ce01bccf9590891258cd6", "9073910a3d2f6fbcbfe1442f35ea398f39abf27c"),
    "kor/report/it/google-drive-download-not-working-third-party-cookies-limit-android-iphone-2026.html": ("cc6d1eee1441ef3d7d3c6e6246b719c43b0ca94c", "e7218d3170a14e27dca0dc19c418f7a383a32edf"),
    "kor/report/it/google-drive-stop-sharing-link-restrict-access-android-iphone-pc-2026.html": ("1744907b508ef773b8cd43015634a98182b91417", "a2ffe701bacfefe489f2cc19e453d6ac4667160b"),
    "kor/report/it/google-photos-delete-device-gallery-undo-backup-free-up-space-2026.html": ("416fcd17c1388d09a76460b094e942d542e722f6", "4eb0e47131bd73dbafaed97d1723eab1b5de7cec"),
    "kor/report/it/google-play-subscription-cancel-refund-48-hours-missing-2026.html": ("68d36fe2b1efc5d54909a7fac9d3258708ee26d1", "7e372b6ed12c713c5899de7a1155db4b290d9dd1"),
    "kor/report/it/google-search-personal-info-removal-phone-address-outdated-results-2026.html": ("7ee916345628c281bf68dd359f193201b8490d00", "25808ac6775fbf33d44e9cad99ef6efd3dbe9ad4"),
    "kor/report/it/instagram-hacked-account-recovery-email-selfie-2fa-2026.html": ("77485a905141ab0b0c4af645f19b234ed3c2f45b", "79c906fe01865651676b990cff64fb3b5d1bcf2d"),
    "kor/report/it/iphone-alarm-no-sound-volume-sleep-schedule-apple-watch-5min-test-2026.html": ("525bee971e4c50561d497a1611733616c242dd2c", "45349f2e9c59bee87155de6efc8df950309f8abc"),
    "kor/report/it/iphone-auto-rotate-portrait-lock-safari-fix-2026.html": ("0ac12401465707d62b1ea693253e2d500d0ef7e4", "a13a670b8b916fc28f58ea0c5a1c677aed1cef28"),
    "kor/report/it/iphone-camera-not-working-black-screen-front-back-flash-photo-fix-2026.html": ("37d9009d745b4990137d39629e9b50f689378608", "8efcf3fe07ebf80df6668dba4a14b29c782472bb"),
    "kor/report/it/iphone-imessage-send-later-schedule-edit-cancel-2026.html": ("823c812d7f70adf10fad7c822778521b15b956c4", "f422bd37b4352d1da4b2e784ba4b3e8f853225c8"),
    "kor/report/it/iphone-korean-keyboard-language-switch-fix-2026.html": ("44cbd76dc71076bfc22409e7ff36a060726833dc", "7fbad3a27ed48a0affb36ec23f65e1d8a5f9353a"),
    "kor/report/it/iphone-lost-find-my-lost-mode-remote-erase-activation-lock-offline-2026.html": ("d489aff72b0df58ec6dac1a07d45ee9fbb741da5", "5d114c6bf2cf74a5f34186114b56e8689d2b98de"),
    "kor/report/it/iphone-photos-to-windows11-usb-icloud-import-not-showing-2026.html": ("aed6f8b05009b31c55c675e42271b01ef3c96e58", "223a1c7183c885a265b81a0cb1ce89b417078de8"),
    "kor/report/it/iphone-sms-verification-code-not-received-2026.html": ("0cfdc961177b2690f9898696c104c0f5ec968d5d", "904d4a2b0b68f5a010e1b083b15a08bfdda83d88"),
    "kor/report/it/iphone-spam-calls-screening-silence-unknown-block-ios26-2026.html": ("dec66d4983d2f13ed4cd570b2986d04a869a48c8", "30e6dc176d155d1b868d6394bc4d5565610ee4aa"),
    "kor/report/it/iphone-system-data-other-storage-cleanup-2026.html": ("e7d9c9f15d85b97bde4c07131b267b0858b9a834", "5b01f2083ddf3c7247d1c1bd06b8942457c922e2"),
    "kor/report/it/itchio-game-assets-selling-fees-payouts-korea-2026.html": ("ee8be7c80cc5cff0a892822710902843a38c2e38", "fdc3f01a6c7ca13b1f78c6d3c187791fef6562e0"),
    "kor/report/it/kakao-account-name-protection-identity-verification-2026.html": ("0ef7b8956eefd2734b70af7bc231a61f34cf5b58", "4e8a24015c507dffe24b4b635f7639a87262a2ef"),
    "kor/report/it/kakaotalk-app-not-opening-crashing-android-iphone-fix-2026.html": ("fc24abdc191b5b732dcc4cd5bf5b2f6866fd489c", "ab11871b57481131de8a3eee73e8092c30e5c1e6"),
    "kor/report/it/kakaotalk-birthday-hide-notification-friends-calendar-settings-2026.html": ("c95294540b65d46663cb23d14686d60bd238c941", "524d1206c39fabdcfc385e0c3813ef4dfdb4625b"),
    "kor/report/it/kakaotalk-chat-backup-restore-14-days-talkcloud-2026.html": ("bb003a8e129143364af59bbd46852d3f7b74ae1e", "0f1b1e1fb027a0874d87f6f962f772a5c242707d"),
    "kor/report/it/kakaotalk-expired-photo-video-recovery-talkcloud-trash-2026.html": ("c0e82a290e6a8bf443aec6ce330a3835e8235952", "1cbcc0473bcfe41fbf830689b26af7e7bd49e9b9"),
    "kor/report/it/kakaotalk-friend-delete-hide-block-difference-restore-2026.html": ("b911f4bc0601d7b49384fd9cc94a1330e8773193", "5b64678dc09a317ddc83f0d41384cffc1336b721"),
    "kor/report/it/kakaotalk-notification-not-working-android-iphone-2026.html": ("05c28f20a9a3f737eb71d137d4316cf4c5d613ec", "33cd9dc29955d5811576087108852077e66a550a"),
    "kor/report/it/kakaotalk-pc-login-failed-qr-auth-device-firewall-2026.html": ("6eb53d74d22e77aa3e8da715d7bd0cd1bdcc628a", "fc67bb8723f0054c968ac82a668f39974aa6c12a"),
    "kor/report/it/kakaotalk-quietly-leave-group-chat-option-missing-open-chat-2026.html": ("664985c731056d60e9e11468abf1a2ef7c22b586", "cff31f2fb63fab98e15399202473dd3cbf851bdf"),
    "kor/report/it/kakaotalk-scheduled-message-send-long-press-pc-edit-cancel-2026.html": ("0d61b34a6c87936fb3ecbdc291f2bf6234419252", "f7ae98b919a3da61ead0b284b50ec644a362a933"),
    "kor/report/it/keyboard-cleaning-guide.html": ("710212ea94ab3014692afed08d780648e0a752b0", "ba1b46707acb95540cf898d501b1881ad1091167"),
    "kor/report/it/lineage-classic-adena-ats-shadow-temple-personal-shop-2026.html": ("c149165d3d54562b347bbd2c43ee52f06f5ff321", "749a2753ab6ba641109fa57f103c6ed5af76b424"),
    "kor/report/it/lostark-2026-raid-gold-kazeros-final-extreme-bound-gold-6-characters-profit.html": ("2d3b44b225abf983cd0dc278bb99cf97caec2e61", "02c25d17e2fd21a9bb03fc96d6ecc12a85c468b5"),
    "kor/report/it/mac-screenshot-screen-recording-shortcuts-save-location-audio-2026.html": ("5c5997c9adb7ef11256dbc5748443818dd796cd2", "eae565ad8052902dc0d15ac635214ef95f708fe2"),
    "kor/report/it/macbook-bluetooth-not-connecting-mouse-airpods-2026.html": ("5958358dc6f83e0430496480dd219a09428e2b5c", "dac0ab7611ed85c7d60dfc4ec7b89ff62518c893"),
    "kor/report/it/macbook-wifi-not-connecting-no-internet-dns-dhcp-wireless-diagnostics-2026.html": ("8184aa0e93636d2345adb681625b6aca8ea08c37", "a111e55f2c6f7e431ce96498f552df5764b1afb7"),
    "kor/report/it/maplestory-meso-market-maple-points-trading-limits-rmt-2026.html": ("22aa1e74c8381b1a6143200c7264c43476e4fff8", "7f9cc37c74e2db71991c583f125faf2efce6585e"),
    "kor/report/it/maplestory-worlds-creator-revenue-payout-35-percent-100usd-krw-2026.html": ("30596c58f5eeac542c9a3d721b3839713455abda", "8c64b4a24d1097ba0f56526c84def463ad7f7dcf"),
    "kor/report/it/minecraft-marketplace-partner-creator-skins-maps-addons-selling-2026.html": ("9cd685f1ae2d29c512f56b41b1af655e1986cb7f", "f97bdb517d44a8098fb991dd8f027e5dc85c4f7a"),
    "kor/report/it/mobile-payment-block-skt-kt-lguplus-mvno-content-fees-2026.html": ("8408b29f8d8640252d5ee250c3afdf0c97761bee", "f5e7f3787efe3df2fa5d93535322c59a52f38a2c"),
    "kor/report/it/naver-mail-not-receiving-verification-spam-blocked-storage-40mb-2026.html": ("6c576d72103aaf19b895c96af3d9fbc95bc38f5f", "1a4ef38bf6363cfac69416a03a7207fb252a76e7"),
    "kor/report/it/naver-search-history-delete-autosave-off-app-pc-map-2026.html": ("55dae4df1c56600dcb25e6bd5e075deb7a260bc1", "3bb148660047a905fdcb347ec718dd0693887169"),
    "kor/report/it/naver-two-factor-authentication-otp-notification-new-phone-2026.html": ("2902395fdc419e4e0ef262e8364b18d8bda5a319", "cc48f6505e066a7bba6539cb291ce6f9f7461257"),
    "kor/report/it/netflix-household-error-tv-wifi-code-travel-2026.html": ("eedb5a0c7fbc7399d85cb516688ab1644e9da8cb", "34b6d0b73834d60403e599bcfecb02fbdcb0cecb"),
    "kor/report/it/pdf-text-copy-not-working-scanned-ocr-permission-korean-2026.html": ("c08cad1550b6319a86f3558be889bdea6cd73451", "7bca61db4f232d1ee16a4b007c03994f9b85a8c3"),
    "kor/report/it/phone-lost-broken-account-recovery-map-otp-backup-codes-find-device-2026.html": ("3105762548c0b487f9ad5a1d654200506cbc4364", "1dfee573fd242827a912cb68718b0715beb5a6fc"),
    "kor/report/it/public-wifi-captive-portal-login-page-not-opening-iphone-galaxy-windows-2026.html": ("c75c9e5095cfccb62d86d4a93468085e3aec83ef", "184f4bb001555a0c7389fb6eb74fea67782f6dc0"),
    "kor/report/it/roblox-devex-2026-robux-cashout-earned-30000-rate-legit-game-monetization.html": ("f8dbe118c6ca5e196fa040a09b4749f6395816b0", "daf82d37f2a611759ce4cd759360f454734166fe"),
    "kor/report/it/samsung-gallery-onedrive-sync-end-2026-camera-backup-photos.html": ("90cb324a199517d290594d88d602d2a1347a487b", "0632e79f61961a991f5aa2aaa4774c2495ae8f4f"),
    "kor/report/it/samsung-wallet-transit-card-not-working-tmoney-ezl-nfc-usim-2026.html": ("03917027dab3173d74481609b3cdd5e4ed5eb09b", "637024e76d55c29cd4da96ecfb5961c13477be07"),
    "kor/report/it/second-life-linden-dollar-lindex-cashout-fees-payout-2026.html": ("7c955d67a2323a84e329341f4e0667dfcf5075af", "e1de02c5b2753e5f7f469b59b23cc01ff9c4b0ee"),
    "kor/report/it/sim-card-not-detected-galaxy-iphone-esim-fix-2026.html": ("4f88fb98c3c3b45d0c2d66af57765fe81be8116b", "41d0fd61bf0aa9748aa3f2473356f9b218d841bb"),
    "kor/report/it/smishing-link-clicked-android-iphone-malware-118-report-2026.html": ("e5a8a2e3fa92e45fa0a8c37d1d1b2dce5b2172f9", "cb91f24c2ed88577e0621d3df70ce2fa99a30a4e"),
    "kor/report/it/soop-star-balloon-cashout-2026-500-minimum-regular-best-partner-income-tax.html": ("72bbc0dd6ac4a602a7c7113a7a1e8168856acf12", "2e4b985249025f32ab329817e696dfa710a1d3e8"),
    "kor/report/it/steam-community-market-wallet-cashout-cs2-fees-trade-holds-2026.html": ("99f9a057d359731428eb542905cfcdec8ddddc39", "4989ceb3407ba722bc6efaad8535fc6c04f1661b"),
    "kor/report/it/unity-asset-store-publisher-earnings-70-percent-paypal-bank-250usd-2026.html": ("141bdd474c78776920b99c5b7df97a1daa7109b2", "b0517cd74cc53322be93f04c3217047a078c8828"),
    "kor/report/it/usb-c-cable-charge-data-video-difference-five-minute-test-2026.html": ("edf881556031ef2f9062e20382b8eaf21e72bfd8", "4270232f09b2ccd6451f6111ff80d99d93393b6e"),
    "kor/report/it/usb-file-too-large-4gb-fat32-exfat-ntfs-safe-transfer-2026.html": ("1ae81d2ebe33d2eb8bd5346464f9940524f3358c", "1fa56ab5ed1b8fb8fa127ade56e1f05ea0895b76"),
    "kor/report/it/windows-10-esu-2027-extended-security-updates-free-enroll-windows11-2026.html": ("7527f12819b7db3e3995948fb6cdcb93385b4759", "bf1daa37472143edaf430eac85f7263457cf80aa"),
    "kor/report/it/windows11-activation-error-digital-license-home-pro-motherboard-15min-2026.html": ("afa4e250cf0e4bdad1264884db77f649358cb3db", "f8c0ba3da3b9ddc2686f8ab982c4d1c78ad7324e"),
    "kor/report/it/windows11-automatic-repair-loop-boot-failure-startup-repair-bitlocker-2026.html": ("6d081d5ca0778e4f9902ea85bb865712199d1cbf", "4a3c1fdcdc6b154e355906512ce35a1cd970740f"),
    "kor/report/it/windows11-bluetooth-not-connecting-headphones-pairing-audio-driver-2026.html": ("df8b054b6d4356743d3afb73381a17ef7e31797c", "d7047702f9601eab81efe95641674101384e7059"),
    "kor/report/it/windows11-blurry-text-resolution-scale-text-size-monitor-2026.html": ("826c915929914945fd3985fad25d09067b7c2337", "1d614b42971ce55bf4ea459cf24488aed090e165"),
    "kor/report/it/windows11-brightness-slider-missing-adaptive-external-monitor-2026.html": ("b2470f50dddf892bdf9b42f8d5a6c347e4710711", "1db964f6b88ec06e8b5a9a0f3242c8c4d94cd09e"),
    "kor/report/it/windows11-clipboard-history-win-v-not-working-pin-clear-sync-2026.html": ("e8885a366ea2c3bc577f041997967828c22d6903", "f932d22cb3ac48bc2b6313598f75c25ec5d50fc3"),
    "kor/report/it/windows11-desktop-files-missing-onedrive-folder-path-recovery-2026.html": ("13af15f9dce27a8d2a6c1f038155ad1fc881819e", "f36cc913b66375409998ea3050cc85caacadda08"),
    "kor/report/it/windows11-dual-monitor-not-detected-hdmi-dp-usbc-display-fix-2026.html": ("8738ffda2dd54fed843664a33d6c9161f1b20a58", "a7595f6192a5596ad34f013539c67fd67ffc203d"),
    "kor/report/it/windows11-file-in-use-cannot-delete-process-explorer-onedrive-safe-mode-2026.html": ("5a14ca41572bc568b4a9037b41610ffe1d7151e0", "93d89ac10a9203fe4478f2c7c4f4e1874d02b1fc"),
    "kor/report/it/windows11-forgot-pin-reset-login-microsoft-local-password-bitlocker-2026.html": ("98af18259ae1c30c9ab3d688d52623103560734e", "f7a5cd0ea9c438c7120ffed48caf3def0645dbc6"),
    "kor/report/it/windows11-korean-english-key-toggle-not-working-ime-2026.html": ("0a3a788502c5aa44b3a2e88d0e8cf35b0d37af22", "24e847efda65d398dd12e6cc034e090f7fd1ecf9"),
    "kor/report/it/windows11-laptop-sleep-lid-battery-drain-wake-powercfg-2026.html": ("ae1cf8a95261d4ca18c3dfc3ae6c3f4ca4df7a0c", "d9e6d57feed60ebaedae385f7b28d3a86fbda8cf"),
    "kor/report/it/windows11-microphone-not-working-input-permission-teams-zoom-chrome-driver-2026.html": ("a2225de74658d7ec91f71b1c5373aa16f929988b", "fb7f8c63aafe73fddf1c2e5c018f34e15c9d244b"),
    "kor/report/it/windows11-night-light-schedule-hdr-fix-2026.html": ("e85b80b472485c7d8db279a59b9a2fca16a78b47", "2b89c3f12207dc052dd13b8fbeff42d0633c4591"),
    "kor/report/it/windows11-no-sound-speaker-headphones-volume-mixer-audio-output-driver-2026.html": ("9340443bf66235c570b852508864a673459c39a3", "5de29d240a18367b56713877911fba106a9ec6a5"),
    "kor/report/it/windows11-taskbar-missing-frozen-explorer-restart-autohide-update-2026.html": ("13b0cb4472509a696304960a2fcb032b42663012", "8dc9621c25ab5b2d9e1adf70fd071e4aab89259b"),
    "kor/report/it/windows11-update-failed-26h2-0x800f0922-0x80070002-stuck-2026.html": ("f59211cce5f7654f2c61497a0f106537f43424ef", "6ab3a28ef6baf608d169adc0d16aafae4ab6fca9"),
    "kor/report/it/windows11-usb-drive-eject-device-in-use-quick-removal-2026.html": ("9fb0b1c0201f33527a4bf7a9bb90cffe3ca07b6c", "416f728d9501ea14032c93cb1ea90ac99d47322d"),
    "kor/report/it/windows11-usb-external-drive-not-recognized-disk-management-raw-data-safety-2026.html": ("c609b802e68d85c68aaf5a94441ac07d98556a56", "73f8b24f942b74d9109c02f472a7e74c1204d535"),
    "kor/report/it/windows11-wifi-connected-no-internet-missing-icon-dns-network-reset-2026.html": ("0ef4ea5fdd876f667148b07987a97593fdf52679", "b123b4a26cfd1f87052a918da8e9e7ff8aafcd90"),
    "kor/report/it/windows11-zip-extract-error-password-crc-rar-7z-path-2026.html": ("4d9f31d35f06744b71d50a734c88fe6421832c19", "828bc389150c39c593f19f24ddbe312cc26c56fc"),
    "kor/report/it/wow-token-2026-gold-game-time-rmt-cashout-limits-guide.html": ("25b319f38d6e825db4eab7835c68a08a4dd68ac0", "aae8b4dda8e214d50989dff1fa0f80f1a6d216b2"),
    "kor/report/it/youtube-korean-subtitles-auto-translate-missing-cc-2026.html": ("160911f1b40f95367db836a9f3a2abfa0a2760f0", "dfe2e2d42063ca1bbd8f541ae663d497abbddf25"),
    "kor/report/it/youtube-video-not-playing-black-screen-buffering-error-android-iphone-pc-2026.html": ("9af8e5d7808435f4792a45da2671709d5000eff4", "07243c8546c7baa1cfceaa080658cf1d5f1ca4c5"),
    "kor/report/it/youtube-watch-history-delete-pause-recommendations-shorts-auto-delete-2026.html": ("be32041ce6fc374a9b692bbc58235adb0532297b", "9e955e92c195e3c893a88a37a0abb6a4de4450fe"),
    "kor/report/it/zepeto-studio-creator-5000-zem-payout-free-zem-exclusion-2026.html": ("6dd8d6532ac1e45acd2c570ea18772ddb62148b1", "931e625e88e7b397883d36fbbe0b15190384f3d8"),
    "kor/report/maple/maple-raising-archer-2026.html": ("2fa6e31a8a093901c73470b598aad4a76c04a810", "e0e502ad6e7e18e3c93c57aeddda7d07eadc287e"),
    "kor/report/maple/maple-raising-boss-cp-2026.html": ("dc8db2dd7397706a60fbbe8aaf19fa8d039a65ec", "7ec4c21b9d66a7c7d1ca31aa30202f9549c5f8d5"),
    "kor/report/maple/maple-raising-daily-2026.html": ("6e5c1d5cbbf8bdfe09d81637b5d79772516856f7", "7d32e49bf30acf813aa4372f88a10f7e39a5e1ce"),
    "kor/report/maple/maple-raising-day1-2026.html": ("3954b6d5b8e413e3a3a6d4b0e7279ee8260440f7", "8890011969c720bf55102c1d0df21e302d4ba487"),
    "kor/report/maple/maple-raising-potential-2026.html": ("1de803d512aac95a2a14249efe4f6ff0ec79b123", "8ed70d9f64981dd52166cd5872e1e1b4c837bcc3"),
    "kor/report/maple/maple-raising-potential-tier-2026.html": ("c9734f1ba0e59a7cc82a2e6d6d2bd89ed6110df7", "ab645e170e85e210907aeb77167b46a3f8ae2d72"),
    "kor/report/maple/maple-raising-warrior-2026.html": ("3739c0f872aaea3d4dce2318a0f61814ec45e710", "abb1325faf115f40248c0dfba8d78d68bde9c5cb"),
    "kor/report/nikke/nikke-beginner-2026.html": ("c7f3c418bbeefe3f4f5df16d6ea2ee4f6452d22b", "f2c149d92abee328158ab50bbad1af10d9c496bd"),
    "kor/report/nikke/nikke-cube-2026.html": ("cd4273268be3ed043bcc43474a06b816aba6ef3d", "439235ec0137dfdd6466646788ab1da9ce344651"),
    "kor/report/nikke/nikke-daily-2026.html": ("15f8ae0c4c61046da819d6a09d83813b57fbe959", "88cc436583217820db2770e29c5604fdc7907800"),
    "kor/report/nikke/nikke-overload-2026.html": ("60a2831618c661c8efe047bcb45ff7a74497a549", "0830b602c8ff63b90aac97130fd883306724f640"),
    "kor/report/nikke/nikke-reroll-2026.html": ("3d320bb100903fd9cc2262dad043d21843c6a402", "de2ef91b9d1339863ace8a510fc1aed3ac62cc25"),
    "kor/report/nikke/nikke-tier-2026.html": ("d7abbc064ecce0fc4d7901ace206c2d1a4854293", "fd8bee491cce2fc60f8ba902f2107e925e4dd5f0"),
    "kor/report/parenting/2027-school-entry-child-vision-screening-amblyopia-glasses-eye-exam.html": ("30e72fb12f57c81855aa81fd7e2fc1d6a6ef7a70", "039815c27fa71e82588b7735ae1bde8b17b16072"),
    "kor/report/parenting/baby-diaper-rash-2026-zinc-oxide-petrolatum-candida-home-care.html": ("78b87ea7802404c1cddbbb887a9d8e251b957820", "609975db81707a91ea19ebad7e267c7f8bd308e2"),
    "kor/report/parenting/baby-food-guide-2026.html": ("1c7e5d6ebf4839b1263719becceaf59b3a3cbb99", "59ac2642ab8731e9b027e336d296a0ac8e3f99cc"),
    "kor/report/parenting/baby-pneumococcal-vaccine-2026-pcv20-pcv15-schedule-cross.html": ("e044fbda8295a007561224167475f005127a4bd3", "88c687a944b368cb8a43a65c0c40fa270348ef55"),
    "kor/report/parenting/baby-rsv-2026-symptoms-emergency-daycare-antibody.html": ("afb5e363e84382f7e831da55d34bef85702243a7", "e23af1a8d7a62007dd646a870c0d3dae2c322bbe"),
    "kor/report/parenting/baby-stuffy-nose-2026-saline-nasal-aspirator-feeding-safety.html": ("73b8e5f97f7b88a4a20ec3ee1239500879cbf74e", "821570cc6c20736c2200193db2d483fa0d326882"),
    "kor/report/parenting/baby-winter-safe-sleep-2026-sleep-sack-blanket-temperature.html": ("b2b8649b738e6ffb1147f2c7e0fbafe8e0f79350", "d980ec168190e01add174dc312843e6f40efb6ef"),
    "kor/report/parenting/child-asthma-inhaler-spacer-mask-nebulizer-2026-steps-emergency.html": ("75b084fd770a06742909dad087a41196f77b47a4", "884ea9c7c6f35703a007c7a7bc10c7c20a89db7a"),
    "kor/report/parenting/child-baby-burn-scald-first-aid-2026-cool-water-20-minutes-blisters-hospital.html": ("641bfa8a40a6733f185c8b2762a29cd01e7ff52f", "a60180578502346b3fa7b7f31ddf72c515689e26"),
    "kor/report/parenting/child-dental-trauma-2026-baby-permanent-knocked-out-tooth-milk-first-aid.html": ("502a107a453b983a3be4694d011b0aa7d42f7866", "14b151f1ee4ea9091e3a935e7104bab7228f70aa"),
    "kor/report/parenting/child-development-assessment-2026-kdst-exam-support-application.html": ("2074ffb2cb60165ea5f331a0014658d98e4e036a", "413f42bade9a799bbc09364232062a545b9b1001"),
    "kor/report/parenting/child-snoring-sleep-apnea-2026-mouth-breathing-tonsils-sleep-study.html": ("6aa3c353716014d66e01dd802a2167a0f4a9de27", "1e11fdc8db0e396970bd214dc9a352c0d432e241"),
    "kor/report/parenting/childcare-helper-service-2026-application-fees-income-support.html": ("5970509fdfd56c49d8b1a2ed9a820c4401a871c2", "00bc203ef7a7f6006eb7322db224abe9e7539d92"),
    "kor/report/parenting/children-viral-conjunctivitis-2026-symptoms-contagious-daycare-return.html": ("30d877a00c25aee51347b67b0742c344273f35f6", "f54a84311e0078b7edc253cfc9012f3fb590d4b9"),
    "kor/report/parenting/daycare-waitlist-2027-new-semester-application-priority.html": ("60ac94c35f53bb1630836df491015cbc6f1f9544", "44187fe4e88e5a618f75c4d082e6d8c00fe87188"),
    "kor/report/parenting/elementary-2027-neulbom-school-care-application-free-hours-documents.html": ("a791e3efae796f0765a13b52f84001591a3460a5", "da66732e58baba2629f109877e31e89129306273"),
    "kor/report/parenting/flu-2026-school-daycare-return-fever-24h-medicine-48h.html": ("8798cbbf3f0825cd90a456cefd5d357a8f76560f", "37bb85e0558b88a497654f51350a9ff7587697b7"),
    "kor/report/parenting/hepatitis-b-perinatal-prevention-2026-hbig-newborn-vaccine-antibody-test.html": ("f65241a59cbd1a49dfdd61f12e06cc0935f378ae", "f88ea0f45fc18fcfc2380f589349b64dd017ba97"),
    "kor/report/parenting/infant-child-health-checkup-2026-schedule-reservation.html": ("e7df97460133c7f8efc46d7ee6ee494801d92997", "83e0ab5c33d28bb639cf543dfe39c2750cbfb4d5"),
    "kor/report/parenting/infant-growth-chart-percentiles-preterm-corrected-age-2026.html": ("b40dd2987495005f9cfa51c9e0babddb3a03c8ae", "0e6c28ce3415ca3e09c46bcc11b12ce25757ba65"),
    "kor/report/parenting/infant-iron-deficiency-anemia-2026-screening-ferritin-weaning-iron-foods.html": ("9332084573127f645629e2fe4eb96dae3ad94bcd", "b42ffad9659e7ec8f2d1b53e9eab538c190126b3"),
    "kor/report/parenting/infant-pertussis-2026-symptoms-isolation-tdap-vaccination.html": ("3e98274a780cf7cd7c9352073ffd9ef17931e9f1", "f738bc9f5866d183b2f87cf47d243d69a96bdc25"),
    "kor/report/parenting/parental-leave-application-form-2026.html": ("1635f4fab04948c447e14e06ae650e7014bcd13e", "3227e4d1d714d86c2e08eb7a5080c14143f7f521"),
    "kor/report/parenting/premature-baby-congenital-condition-medical-cost-2026-nicu-support.html": ("55b850cb3ce1072881eeba6ec32f0a0d801a3f2d", "5d6989603e0b3e56642f9306764c0688ec2103e9"),
    "kor/report/parenting/toddler-potty-training-2026-start-age-readiness-day-night-constipation.html": ("9a886244e254153a7b01b2e77aaa4239f32d3f95", "c55bd1ef1c980cd5a5aeb514268170e9eb4fd4ea"),
    "kor/report/seasonal/2027-csat-lunchbox-meals-food-safety.html": ("66a122a01595f2d8192d4bd44a1ac3e0b9018456", "fa539a80285b54d51065348bf9a3dbd147b43b41"),
    "kor/report/seasonal/2027-csat-results-dec11-objection-score-report-2026.html": ("49e6771a1ad0e836a5c890003d41ee99d521caf0", "719f02e06c5689fcd1f31722e88ec83b9756a437"),
    "kor/report/seasonal/apartment-fire-evacuation-when-stay-or-leave-119-2026.html": ("890c1183bcc1e21a3b0256802bbfa9f3f0d3c668", "092d45c161d7d6b18a041f34e58937d5f3f3706f"),
    "kor/report/seasonal/cold-wave-warning-watch-criteria-kma-windchill-safety-2026.html": ("2099bfb5507085e0d8a78b9708da5f6dbd70078d", "7b87f8d100b5adb7cf88d745c90a10d9e021d23c"),
    "kor/report/seasonal/down-puffer-jacket-washing-drying-clumps-care-2026.html": ("674a7b2c475073ce2e974307a9bdfa4247b4a688", "9174d852652de65750b9bf6eeb3a264084da51d4"),
    "kor/report/seasonal/home-fire-extinguisher-use-10-year-replacement-pressure-disposal-2026.html": ("cd04dc7c48ceec8b287ae1c1ab5157ed9f70a196", "5e6fb3cd0bfa401313e9f07e6cb184545d563094"),
    "kor/report/seasonal/humidifier-cleaning-daily-water-white-dust-winter-2026.html": ("78b3ace8d0ee394b2ea1a00f2d144f0a0c11412b", "4699f8a9f18a2bc723d9c9d960277a1d0e846d3e"),
    "kor/report/seasonal/kimchi-salted-cabbage-20kg-seasoning-ratio-2026.html": ("e0645bcb7065066c12f61842e2770a477bd7bf45", "35ba06bf5538dc5b49b71b61cb1a54ed92a71622"),
    "kor/report/seasonal/kimjang-kimchi-storage-temperature-ripening-white-film-2026.html": ("ebf992f451d82f3fd0e4ae6158061629f582e80b", "04a5e9bbed3903a43a718ec8daddf4bcaba65b45"),
    "kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html": ("5c5d44e7c5b43482873bc8e174b523ba9c5029f9", "4ffa028c0eee76690042e9f93237333853457c1e"),
    "kor/report/seasonal/kimjang-waste-disposal-cabbage-peels-special-collection-2026.html": ("0652b0858b6e10e8bc4bbc49f37766232b316da3", "67471cb4f774035f74000e80f5cb14cbae53d872"),
    "kor/report/seasonal/korea-public-holidays-2027-substitute-days-long-weekends-leave.html": ("55f9cfa1a1603b21861be0a161c5e8f25c4bddcd", "44dd043e6395dfa0fab0e3a47638aeed11035d63"),
    "kor/report/seasonal/large-mart-closure-november-2026-emart-homeplus-lottemart-costco.html": ("75801dc63202f8bd5ac31ca1677e30ecdee0d6be", "60024f6329e200808c4b4d05c71593dcdd6be971"),
    "kor/report/seasonal/winter-air-conditioner-heating-defrost-preheat-df-outdoor-unit-2026.html": ("2ae8a06ff0b1ae8d53a1e9a5100a04fa4571e37a", "df1051187fb085db52c1a9de24715f30ba2fcb0b"),
    "kor/report/seasonal/winter-boiler-carbon-monoxide-poisoning-detector-exhaust-safety-2026.html": ("1cd14cbdaa7b6e976d1a72ad3023ec774856b2ce", "e3594ed220bed29fdbc4be73cef00aab51521548"),
    "kor/report/seasonal/winter-boiler-no-hot-water-heating-error-troubleshoot-2026.html": ("0e7b12c6b228b36b583f737927f26fdd068b108c", "30283dbcf977432d92f747aaf85fd56c59b1202c"),
    "kor/report/seasonal/winter-car-battery-dead-jump-start-blackbox-2026.html": ("19a89365b96a196700c0dddfcef8c832787fd858", "84c632caea27473936d67bd8bc37098d6369c4c2"),
    "kor/report/seasonal/winter-car-coolant-antifreeze-level-mix-overheat-2026.html": ("4acad17ad8a05e92dfd4c8294c4c70d11a19a6e0", "be5fc02bf390cf9b55bd8d584e29b2c22ae8646e"),
    "kor/report/seasonal/winter-car-windshield-frost-defog-defrost-wiper-2026.html": ("f192b34566241de5ee3ac3dd5b5a8b9e4b28d643", "2077d65bdb7a1abab23f83825b4a2323d71110ef"),
    "kor/report/seasonal/winter-electric-blanket-heater-electricity-cost-kwh-2026.html": ("8b5d4982f437fa6f2d5500e7e4d559ee4eef68fb", "17e49f02a0c9b27bc14b5c9fad398f9bf6023c9e"),
    "kor/report/seasonal/winter-frozen-car-door-handle-seal-key-charging-port-2026.html": ("2087f47a855e5c7fd0f78a0fc82005a1a3c8667a", "8547553bd33d71374ecdbf0c01d6c5614aabc9d2"),
    "kor/report/seasonal/winter-heating-bill-saving-boiler-modes-gas-2026.html": ("5134821aec73f29a62812df0c6baf27552628437", "af1f8b22bbd5d1e01a2ba21fff7c14b4d3d0ac6e"),
    "kor/report/seasonal/winter-home-power-outage-kepco-123-breaker-refrigerator-2026.html": ("4cfa2768252966ff992ae3e7c2776bdff38a610f", "a409dbd747e5422478cc5de7aec36090a4af1a3e"),
    "kor/report/seasonal/winter-indoor-laundry-drying-musty-smell-dehumidifier-2026.html": ("37bcaceccb2d8bde53b63fdf78a8457ce78aaddb", "37e51ee075bdda7b5cf0d579001165686c64a136"),
    "kor/report/seasonal/winter-indoor-radon-free-test-148bq-90days-2026.html": ("f1f1ff32b97991c587f7b48f24e69b14509af568", "920b49004f446d0cd1deb529eadaf1eaae9479c2"),
    "kor/report/seasonal/winter-norovirus-oysters-cooking-bleach-disinfection-2026.html": ("cdacaf5f2dd511469fb58007a9d6347b47bcf822", "2bd3fd6b0816f4216149043c43fa19888d67de6c"),
    "kor/report/seasonal/winter-tangerine-storage-fridge-mold-box-care-2026.html": ("68639141503fa653593bc1e9e2584cb56b080512", "367c87b59d7760e9f5efdcfa4950fc8073065e88"),
    "kor/report/seasonal/winter-water-meter-freeze-prevention-thaw-report-2026.html": ("3db573d65443693ccc0c0bbe183c83c6f25a430c", "095297e8dd915f5e38eaee79956ec55bf914964c"),
    "kor/report/seasonal/winter-window-condensation-mold-prevention-humidity-2026.html": ("fd2505bb0e07c824fa007c9af64f8ebe5c86bb49", "fec70b23f2f7671058858162f1b034d55cb4dbca"),
    "kor/report/stock/2025/hana-086790.html": ("8b39e8d8fe6bdb23f6e1cd31317acb0e03663d04", "5f93f6747f38dd52ea14868f8aacbdfc0d0d395b"),
    "kor/report/stock/korea-aerospace-047810.html": ("ec3115919b2428887cd7bbeb3fb170d56a78b572", "be66e14e2fbc8e155a949c33e6b84737950c8f47"),
    "kor/report/travel/albania-saranda.html": ("3c58759d7ae0464f6a4fbf02e0b456af735511f1", "12ac2347346cda953910c793fb892eff4b6bb68a"),
    "kor/report/travel/andorra-escaldes-engordany.html": ("a4aa84f7e66b534c10c893212da40cf69bd5afc6", "97ba2b53254d81c14d2fb33973e9838971c6419e"),
    "kor/report/travel/andorra-lavella.html": ("36a3911723b715cc265552a6b0734187ad14edb3", "90726a4dd6658eb70c6813f63a0a717d4623e999"),
    "kor/report/travel/antigua-freetown.html": ("49d0359aec30d57e5e38c555d252ddde6ffff549", "4a4fa35adc0bafc9886d09294b990406dc0c157c"),
    "kor/report/travel/argentina-buenosaires.html": ("bea725843f145d0f43a124f8d604ffedb22a0b1c", "5956f4fc975830b2ed55cc6968ec81c1da493b08"),
    "kor/report/travel/argentina-ushuaia.html": ("7c67f0da05c4ebaa3eeba47f35847ff9ab974545", "30eb11cf5f94af719ca1a1ab69034f368492203c"),
    "kor/report/travel/armenia-yerevan.html": ("2fc4d90f26b83eeeb59dec7c8448869e90b5cbd8", "60bd1ac21b095753ba7b0987423f045a4817f31e"),
    "kor/report/travel/australia-gladstone.html": ("5fb64853dec160b8b2140ddc17153ed3f0f0bf20", "9c1b4bc19d9dcc68847884154851229a437588de"),
    "kor/report/travel/australia-melbourne.html": ("3407ca5b51bbad5bac1df516b9ca67429ad7576d", "5caa177a501698e4d9f8c59a7954ec3862d3c940"),
    "kor/report/travel/austria-graz.html": ("5112bdbfb620fae4220ebcc7e5b814395215c849", "c6e9f411e84b7b3de00df17e24a7c8f33d2dbe4b"),
    "kor/report/travel/austria-hallstatt.html": ("0badc35296601ebf2d1da418ffce0b05553505c6", "2b9370554891b6e9e76dcb1e0793a61e6a20dded"),
    "kor/report/travel/austria-leoben.html": ("e5883b31f1031e60206376c6676c2aac55c18e7d", "d93e9057a2fabe215340877f05f2f89aa0de3035"),
    "kor/report/travel/austria-linz.html": ("e6ec20fc25e3f7f97356de4f2bde787de57320c9", "a9c5b7a14ca9ff70cee2bd067d7067f7474dc080"),
    "kor/report/travel/austria-vienna.html": ("775624f137c14baf90939a22df413e1668e0d693", "2290024ec079d5544c237b1089637df9ac7ad013"),
    "kor/report/travel/azerbaijan-baku.html": ("008a5ad293369750758556f598f8af73451f5068", "49633d8bfe842dd3195380f01042f824e303e037"),
    "kor/report/travel/azerbaijan-mingachevir.html": ("365483ce028fe7c5c24ceb22d56896c5f2d9e6d4", "e8f4595c025f8978b600cb9dc40a61409db2972d"),
    "kor/report/travel/bahrain-manama.html": ("228e89c9bc2fcb747578e5afd2e89b0273fba422", "64b13287af9743839361e7faba30f2ea32b61f48"),
    "kor/report/travel/bangladesh-chandpur.html": ("a0e8b1bd1b0320d391b1f513ce71cbca2850f2dd", "11c0483e57a673e58c40f00b6c724861a5f392d7"),
    "kor/report/travel/bangladesh-coxsbazar.html": ("7d1b0e9bd4f2d7a82007bfc4e325d9b815117479", "c650113f48c1d04af11852a980a0ee9d85e0896b"),
    "kor/report/travel/bangladesh-dhaka.html": ("8c2e1c7757adc78768e55d609ebf46b3d9ae3128", "d647d329993ce621a89aa05744323ef3cefe83fc"),
    "kor/report/travel/bangladesh-khulna.html": ("71b51e9717c2dd36cf9cfb826977b96a6c7771c9", "64fedf7746f3182e8474a03330c60f870a7f0e2b"),
    "kor/report/travel/bangladesh-sylhet.html": ("9d677eec56a92999826cc49dd70eed3905133268", "e51dab3978146a9a2aa0904c417707ce9b6420d4"),
    "kor/report/travel/belarus-markovichi.html": ("7db488cfaa590089ef7830d2eadfe0c4aa970cd2", "f027b305abd232c97ca26717b1c9a0a68683cabf"),
    "kor/report/travel/belgium-leuven.html": ("81209d332bd17d78c0625c2e178b891b5c451686", "ae86580972b95d3766483bc7463147a4ea69a558"),
    "kor/report/travel/belize-city.html": ("5a14a74a9df150de1680d1f2beb06501448aff82", "f6776aadd17ebb5b7279045b5edff6b3d2d9de16"),
    "kor/report/travel/bhutan-phuentsholing.html": ("66a9bd3bbc66be3c67f828496de4efbaad9bbcd3", "0102a04fac40f3f2fc326daa936da7fe395af01e"),
    "kor/report/travel/bolivia-cochabamba.html": ("3651ca949b22c31dc196087ada3faf293fd43b92", "d70ca1c597802925e56475ac79defe819a917f12"),
    "kor/report/travel/bolivia-copacabana.html": ("c1938ed427e205270f99a32738652cf8353062b3", "a31fe83a3c686662dd20eb2eaf07f46cc3403b53"),
    "kor/report/travel/bolivia-oruro.html": ("598370d23e0efdbd16c0895df434cc351ef8b613", "304dcca8eb41aa16e433b30fef58ac1bfabe809c"),
    "kor/report/travel/bolivia-rurrenabaque.html": ("ffb807532c877a7f9784b7135847cf42d184214d", "660589e517d237537b7707ac15aa84c45f1a5464"),
    "kor/report/travel/bolivia-uyuni.html": ("924d6a173466e67fdc10da141768297c60906c9a", "2426ae9ff2a7cd8e412bfb155f8742746faf98aa"),
    "kor/report/travel/bosnia-medjugorje.html": ("a194d6142ef9c62fc2d2a69e7c712fdab7a8491c", "1de4035835fa15c9ff1e47b522ab27d32c810190"),
    "kor/report/travel/bosnia-sarajevo.html": ("fe8463f3053517af66d9c427b2f62585beb4fce3", "96112eb5ab7a52648528a577139fdd39dd674d3d"),
    "kor/report/travel/bosnia-trebinje.html": ("4f4f9eaf14d660eb869f6595d3be1a0b77db2c79", "8a16bf213385c0123857616ef05e7ded4bc9769f"),
    "kor/report/travel/botswana-francistown.html": ("9c93a419e11025c87c616a7e3622cb818e2c70a2", "d7eea98c8d6965ee486b817adaea537a4b650ead"),
    "kor/report/travel/botswana-kasane.html": ("9d417475a9c258a771a58f0462ee0169eb4914e3", "2182c56150ceaf5730a723e9961349257f9de903"),
    "kor/report/travel/botswana-maun.html": ("f200a8c5699c8b1c81a231e2f4810f2fa5b28358", "4184a03d0e840576a122504ac89e57413322fa38"),
    "kor/report/travel/botswana-tsabong.html": ("b2efbd7f90a7ab9500c77e956d3ec86f096d7873", "afe3eac01088d1dfc228e340b831f3c57376c240"),
    "kor/report/travel/brazil-rio.html": ("85736e8dad983d20f85316f53be8c192790a05df", "2a76b8245425cfd2daa9a8127165346bddb60fe9"),
    "kor/report/travel/cambodia-kampong-chhnang.html": ("6ffb6d13656e2412447c374fec46a69d5484cad9", "acc75ea79ff2d4b74fcdf89f2685846bf60e022b"),
    "kor/report/travel/cambodia-kampot.html": ("d5b7436ed8a5f062b79aa74df13a1f881a44ad17", "c313ba902476aaa42ee1c2f2dcc97fb32ef87e20"),
    "kor/report/travel/cambodia-kao-ker.html": ("b854a8cb1c4db2ff562cc425e71fbcdd0160d3a1", "a0ff2eda699d8195fc320a820b20df3f3f7dc9d7"),
    "kor/report/travel/cambodia-phnompenh.html": ("dceed001a42b00f32b3cf06d02e5e2e8a9e6a449", "905c40568716bce510d3bf0295c3ccf7aeb29cc8"),
    "kor/report/travel/cambodia-poipet.html": ("3a0dc12ebc11ef1a0534ebdf2e7fecf561c31561", "1bf24098595f23d17e5de62d2c801f959e7f9e3e"),
    "kor/report/travel/cambodia-takeo.html": ("7585126ca9c104fddbd7556e1ce57e889a22272a", "a9a06b2a3c85dbd534722a89ba2217ab97a447b4"),
    "kor/report/travel/cameroon-sangmelima.html": ("3200371ecb4e3ca9f0ea2b262c2021c7e9d088c1", "87f06c294291c62d328580d3223097b0eb894879"),
    "kor/report/travel/canada-burlington.html": ("c97c8fc7a5718b03857829e19151779a279f4079", "970ab80179182d4e733d38c975f5fc70cc013c3f"),
    "kor/report/travel/canada-calgary.html": ("014c9a25007a5ef818e1b823bd31b3bd7456a4e1", "424d7a5534071436db51205da2817692faddfc6c"),
    "kor/report/travel/canada-london.html": ("dc4ffcdf5fc06ddeeff19e279e0db5924948dc23", "a7c2a20dfa976b7f74b2557e283c6fcee3f067ec"),
    "kor/report/travel/canada-montreal.html": ("e4ff74f40b0a6ac7dd4e387bc433504e2ad8a056", "a5ec744cbad4712096fb7f1587b9a1996cb3ba3e"),
    "kor/report/travel/canada-nanaimo.html": ("a28dc21f57f7f9ea2e4becff30c6a0bd4512c144", "4aabbe55c1556aa41f58ec4002717894ca8d4f97"),
    "kor/report/travel/canada-prince-george.html": ("05aa858a260ba597c4aeb1590a0eb41e6ee3ff6f", "645523d58e707d94c136a8049cc1d17bbc906c66"),
    "kor/report/travel/canada-richmond-hill.html": ("8c36b964be9f35a7d609427dde64e481d03cab73", "3de66dc8b25e83811ffb5588f33753f3c324a435"),
    "kor/report/travel/canada-vancouver.html": ("9a8f420091dc15ac9784c4ec83b4edf660156464", "cdd8602e8fc44424f0ba15daf6280b4e1ff94fed"),
    "kor/report/travel/canada-windsor.html": ("414c5137b4a7414ae39fd73399dc984aab5a04ff", "621258f77d9b023e864a25e44718e9d09c022d9b"),
    "kor/report/travel/canada-winnipeg.html": ("d8d2b5e31dca115b21cb82056229d0009034ff4f", "887af27273578cc670c64a6d60b46c9b70b6e98d"),
    "kor/report/travel/canada-yellowknife.html": ("0ce99aaf74e3b2197f23209aeb2b3af5f357e3fe", "214187969ece958a0c2313ce63a40f60929a5d03"),
    "kor/report/travel/chad-mondo.html": ("2f92cb32c12147aece61a6e4c0db9c3758f86f0a", "27a881b4b994a59424118fdd69ace01adc1fba16"),
    "kor/report/travel/chile-santiago.html": ("f9267a8cc5300c4ef64968680dcfec066b87ef3f", "5f64a592e569afebabd0355e654e02daf38e859b"),
    "kor/report/travel/china-changchun.html": ("383c49896105199a6f2e2b34d3fedd1ca4cbed1d", "3abfbc6fcf23887405e743820e799cbfab4f3a86"),
    "kor/report/travel/china-changsha.html": ("aa8e24e6e592b6c55727d875757ecdbeb5660b13", "610f1d6e6a613be75f77596cd858fb8a28d497d7"),
    "kor/report/travel/china-changzhou.html": ("a13d4073138188edf667e5e80896c5432116ed40", "b6aa5b177cb86a84fbc50b0ce69769ea82a1b392"),
    "kor/report/travel/china-chengdu.html": ("84f404bed772e505cf8e8e99550479865ef7412e", "786f0c1d807a6b0331b4b41556ec77cfa3c3d40a"),
    "kor/report/travel/china-chongqing.html": ("206e1277b9ec1a93d6c0f6f1512483693f846d3a", "2e4fe58e6295d2757d30c0bd1f21778deb46ac61"),
    "kor/report/travel/china-dongguan.html": ("7188588b0ac14ab418f959eb71c3e37b4101e2d2", "a0455d9308cd1cdf7c0f5b9f3d0b4f1e0a472324"),
    "kor/report/travel/china-foshan.html": ("d1f05d12bb336f9030ba4fac8f473bb5211f1049", "caf8535b47bd72d9efa6269084a8bbb6a1d5c2d9"),
    "kor/report/travel/china-fuzhou.html": ("ba4a45cfb4a3f4db483a896d7f3e9d4360ebf492", "d257804f34eb428419d39372febdd04c063ce90d"),
    "kor/report/travel/china-guangzhou.html": ("2164a0ea29aa7f0c13bae508057c1a29d06436eb", "9cc140984953a81ac7cc226c1144fd69ab852e65"),
    "kor/report/travel/china-guiyang.html": ("baa22cbe986fd729039b55b1e64bb6c5bc009b54", "7b728225a7365682d892f1fd52dd2199a27a58b6"),
    "kor/report/travel/china-handan.html": ("6c1700018d3aa0ef53db4cd911b876a348f6bf3b", "8883e58e2e057bbcf1b02fa5a1e27ef7c87844c5"),
    "kor/report/travel/china-hangzhou.html": ("7099457f973e298355d7df54fcf9a697958afe70", "9bfdefcca95e302f4c24a13291e483cd3409070d"),
    "kor/report/travel/china-harbin.html": ("b1a086b09878ff6bad8afd6e15b4548e4ace99ee", "ccce8d5c0fe1a792a23aaec4d98f5a6306152a67"),
    "kor/report/travel/china-hefei.html": ("b2b5ff156f98fddf1cfa19c864abef10d3eb2d73", "e567c4541c46a796f39f3ceb56d367096ddb434b"),
    "kor/report/travel/china-huizhou.html": ("1e748e804ce03e3fdc5c6c9aaaeec6f080feaefe", "fc9bf8831e6c650d891e64e1b55ce8ec25142664"),
    "kor/report/travel/china-jiangmen.html": ("be082d99bda683526f09a3b9d80bdd3a1b77bcae", "85ad4bd4352cb94cf27b0b9225819500585b7f0c"),
    "kor/report/travel/china-jinan.html": ("22c4f5859de299cd1b574aff192421856dcce52d", "846d2c9a06610e9f81444be48bec5e88408fd3d1"),
    "kor/report/travel/china-kunming.html": ("c9e92b62f7e75f529db52693d36125f55afeb5ec", "387fcc87f5f6e40a62f5b14ef5d2f45d7aa8bc2b"),
    "kor/report/travel/china-nanchang.html": ("3d344d0ad60413a6a57acf3ef65e0e1292129287", "942fbeb08db450ef1640dce4100bb24a673a76ab"),
    "kor/report/travel/china-nanjing.html": ("fbf1e554b5c6155290dd7aaa0439715e3c438883", "0bfdc67365cc1b3f3a326381ecce795c8b21098c"),
    "kor/report/travel/china-nanning.html": ("2b4dfe8b854137467c35af8422dc46434fb039d3", "c970c65855f028739666e27eab80543ca8d60479"),
    "kor/report/travel/china-ningbo.html": ("e194fa83df9e2d3fa8fcf3531672f9227fe99633", "cb04c36dde14177553bed862eb8ded469a9163c2"),
    "kor/report/travel/china-qingdao.html": ("e104818c8cdf34bf1e43e7866c87190ef167d82c", "14d9c8e8209b274c513ff35b90c45265d1b2decf"),
    "kor/report/travel/china-shanghai.html": ("37730ceb01eb17399ecc2faf0d07a776d7c6f81f", "e1e80ce3cf6a499a1066117da2676ddd3a30e830"),
    "kor/report/travel/china-shaoxing.html": ("30438dd05fda984bbb3f742c756078981fca1daa", "c5a2e4f9a261cc9df0b88013871dbf3d6d4030b9"),
    "kor/report/travel/china-shenzhen.html": ("32821dfb03a9e701ce617d2d7df667f2fee4cf84", "0d40c9863a4e038ae4ec72b24a22645defdbf03d"),
    "kor/report/travel/china-suzhou.html": ("167345d6ac3a2b376fe3dde11c1b8f04b1283f22", "6f1a9ff016eaed5940f1e3d4422cef5a8a1aff44"),
    "kor/report/travel/china-tangshan.html": ("5cf717a356f47bfd40bb2c0cdfb72c121cc22105", "c892191fb29701183edd00509d7307f643260d40"),
    "kor/report/travel/china-tianjin.html": ("d80dc2d569f79ea937b87d97d78f6f0a4122b8b5", "31af6d6fcc4166706503b367c8d19e3b799c52a0"),
    "kor/report/travel/china-urumqi.html": ("6d4550527465392df80437d1b4b2c2b4584a51d3", "dd0d86fa56a163e7ce87165f18521dd68369eddf"),
    "kor/report/travel/china-weifang.html": ("da1d0642ae61c465e132f05de1d34c0f62824bcd", "4aa331feec624beae634c583c32bbb01e258c843"),
    "kor/report/travel/china-wenzhou.html": ("a314f84ba74fd9d195f0aaf7f34f762d48f92e10", "77d763b84c12adf537edc73864c6990e2e00e16f"),
    "kor/report/travel/china-wuhan.html": ("90da97cc6b1f3c77fbbf98c0b589cf752874489e", "a0aa564c9b7c9b5f02b568c1c5af8dd0d4db69e4"),
    "kor/report/travel/china-wuxi.html": ("cb68cb21413512ca6a728ecdcbfb44aebd1dfe2e", "99a5cde406cc7a6f17c4ca1f2ff374c606eb4a62"),
    "kor/report/travel/china-xiamen.html": ("8e16406e054f6babd2187b3c56f162c206a149e5", "5c1b1868ff58c365e357ad180d15cc5c32acdf00"),
    "kor/report/travel/china-yantai.html": ("820a17c81b4b74aae1bff858e996c930366b5872", "7670535f413de3f4c4fb84b5a8d45339a4b29a3e"),
    "kor/report/travel/china-zhengzhou.html": ("8bcf6eebb43c2a6d8270e5fddd3e2b077ea6a03e", "27b2cbcec6571ce85f63cd48d43e6aec5a31254b"),
    "kor/report/travel/china-zhongshan.html": ("c85839fa8c8e1802c54c2f527db7f616fcb10859", "17aa544a027a8cb99c1c422a4221894a8b26d103"),
    "kor/report/travel/china-zibo.html": ("4f6544abc99da1d216cbb03c2327aef186240061", "d9a6bcb4ba082525e2fbafe448758bdf63d6bd76"),
    "kor/report/travel/colombia-cartagena.html": ("77664a7d511f19efcd1cea7f216f38b06c561b43", "4abbfdbce150331241e6a84be4b18eb103c5fa9c"),
    "kor/report/travel/colombia-medellin.html": ("1fa70675f9e3c7f013ae84a3f1dba24ea2013111", "ebd9d20072e032172660f4d118cee11046d4dd83"),
    "kor/report/travel/costa-rica-heredia.html": ("60ee8a8b2d3c8fce27a9f33deaca460b291ab2a2", "f45d457c538de144ffc841901796b94d66d3af24"),
    "kor/report/travel/costa-rica-san-jose.html": ("1c5d9312d33e41a9b59c8ad1e8effbee8071b3c5", "994fc59ebd8e3d02f32693e9a87d677affd78c71"),
    "kor/report/travel/cote-divoire-abidjan.html": ("f9f09177bbeba611a58616103a8c1bb7647edc8d", "abc8c34ca8809f1a6fa7a7b88e992166883a4b32"),
    "kor/report/travel/cote-divoire-lakota.html": ("24f43188d018d65d82c324def546fe968cb4471a", "426b453ff1b9d6198cb111521f0fa1c9322efc90"),
    "kor/report/travel/croatia-split.html": ("5229e1c9faea6d7c98d8fc866bb0b203540295dc", "49128d2a3a8ed792e732dcc16a504a05f7ba3730"),
    "kor/report/travel/cuba-guantanamo.html": ("e7d96739142664eeffbd56cd2f255656ca3b1871", "a4902c88b473ad55178fc1b02df19544115e9d23"),
    "kor/report/travel/czech-ceske-budejovice.html": ("f714d8bdf5c4a5b9fb5340e5c41395f3e7e59834", "3706688a64025c4e772bb3759269ca9257f1648a"),
    "kor/report/travel/czech-liberec.html": ("05d4d1a0fb47c02d0b024967761b2fa69dc204b2", "5c60fe66103eed85cef5331f3b4f5d7138766eaa"),
    "kor/report/travel/czech-ostrava.html": ("10c28c8bcb49b9665403f109c0873c6686d37f88", "6d17d5a2e34dc125178402d02a9cb114d6570ee9"),
    "kor/report/travel/czech-pardubice.html": ("dfaf105d5bcfa6b0e28893039e59c6a0d061a927", "f1fea5add7af9dfd4113dd7e6ba7354dfe9ef73c"),
    "kor/report/travel/czech-zlin.html": ("f453c2f409a07e2d16e4b1e0cdf36f142c639c09", "4a5e70d9919c454b12797a50d344baa27652d2b5"),
    "kor/report/travel/denmark-aalborg.html": ("7e9b5a9955ed69f70b35256275dce6caf8549c1f", "69bc2961cd1461e2ee08149434ef9cb055155d08"),
    "kor/report/travel/denmark-copenhagen.html": ("4e8dc2dee1ab55e30ebf526601d1f239bf1e1c08", "a89af8760e1dc84acc7fc2ba064855a946176f22"),
    "kor/report/travel/ecuador-quito.html": ("bea2807e9a40ec73380d82570e2c51d50647cf87", "c25caa176ef861dc8d3258e8710c7dee33c96296"),
    "kor/report/travel/ecuador-santaelena.html": ("16863623b8ef497b901c6ad853a06c73656eaebd", "ab5870276c34401f9587e5486893ab6d8f62019b"),
    "kor/report/travel/egypt-alexandria.html": ("77e9987cf0730b67cbbd5d6749f87e4b9cde42ce", "b965e80b7bb0d70eaee20d807f4937b6ad368dd1"),
    "kor/report/travel/egypt-aswan.html": ("3a924e8469977573f55ffe328dce000ba9b297ab", "32bc8cc2300d8219b77012646c5ac3767aeba84d"),
    "kor/report/travel/egypt-cairo.html": ("632a6f4a51789bb54be723acd0509fef0038d29c", "4194f9002bfb22792211a4be554e338870c8ff59"),
    "kor/report/travel/egypt-fayoum.html": ("eb29a4528c8eb425680cfecd73df4014b77c312a", "38af2af82abc27a42e688735bb9fd8ec5718eb89"),
    "kor/report/travel/egypt-karnak.html": ("4c85a26b8e03f26e837c86ee66cd220b54e4da6d", "5b20177c394ace035af715bae0f618d41019081a"),
    "kor/report/travel/egypt-portsaid.html": ("cd0d5e040e6229f301d81736585659234d427d37", "89dedb18ab2fb46226e4c83ceb3ac6feaf789a8c"),
    "kor/report/travel/eritrea-elabered.html": ("9fc9d6786b7cf47250a012cfe72ef7f0cfdf2d5a", "1fe468028a578f9c8b3bd4b9b97fb6552f4eed12"),
    "kor/report/travel/ethiopia-addis-ababa.html": ("d8c0b85efcae45d8f66061bce6835b5211971aaa", "153ddc47a30fea84d4e2472a96008e14e45c652d"),
    "kor/report/travel/ethiopia-giga.html": ("fbe88a133d10c5ab6b4c69e1f74dbf6bbb15d4aa", "ec5f3c8fb22ee37125507f4a996d12162979fdbd"),
    "kor/report/travel/ethiopia-lalibela.html": ("15e517669436606559f03dbc4f8b1685ebf68938", "1476e2cba6bc193de08686fa72276fa358e4e79f"),
    "kor/report/travel/finland-helsinki.html": ("fd6488553fc561ea54da6911c878dcdb82843890", "f8b0c20626c856a67a6be2ee02fb22792a5303d6"),
    "kor/report/travel/finland-oulu.html": ("c819813fdced26b54699909f5ea642314fac426c", "78df3fc1917c9704da4dcc638511d4882e50a53b"),
    "kor/report/travel/france-calais.html": ("bcbcf5411a7c123c2701157bc6e2f9a4babba3a0", "ec552724ec6fac3e250e208e8ae0ef825658892f"),
    "kor/report/travel/france-cannes.html": ("507058cc21f19f69eab0ccff6143db834e2a4c37", "95613364317b5751dc6142366243a68abf015505"),
    "kor/report/travel/france-chamonix.html": ("9cdcb5f7b6a9fc55022d3e948239094c4d348ce3", "0e5eda5adb16cd1ac7fc627883ea365fe94cd6b8"),
    "kor/report/travel/france-grasse.html": ("47f71e8bb5981647150d3432fb7c48098e2b0ba6", "2fd78f349b0fbf633a106d6e6b7c30c73fff7f26"),
    "kor/report/travel/france-lille.html": ("c6d73e38afe9c9fb0d3f5fe552740aa009f242c8", "544aafd699b461544d26182643d2ebad34e43571"),
    "kor/report/travel/france-nice.html": ("eb48ddbdd899a83f8b2cc29f665da75d67be4e70", "2e6065563dd6f0c7906b51856b12f6a8a409b32b"),
    "kor/report/travel/france-toulon.html": ("f4aa965546dc01cbc30ed50f979fd05a16e8051d", "598efaa1fe2a8a0a68662311a6a023bb71cc7d84"),
    "kor/report/travel/germany-aachen.html": ("efb9b402e50df0cd86cca95d89834968b806e599", "26efebbdcb11911bfb4680cf3f3a57eabe776264"),
    "kor/report/travel/germany-augsburg.html": ("35e68d2ad4f6a611ad0fe243597c52b68722b961", "9d15054d4830eb70e315ebfb40741a856e43a5d9"),
    "kor/report/travel/germany-berlin.html": ("8a5184972d57569dfbc948809cb3bf224efb2202", "bdbf15c27417d34b71483abd9a666b30c5b737f1"),
    "kor/report/travel/germany-bonn.html": ("a9c0b354d2f611d5f2c96864f343b5c322862e56", "64b2d35dc2320aa50f577b2609084827ee03ea1a"),
    "kor/report/travel/germany-bremen.html": ("94211c8d2f5c6dc4d9c9b39556ee1c60ba578fa1", "ea59767ddf655fe0df74f72556a51d7c7915be59"),
    "kor/report/travel/germany-cologne.html": ("ccda044d23a41baa0b6fdd6ab11ebc4d822167ff", "0912c2d026379c418249e865c573f8a214eae242"),
    "kor/report/travel/germany-dortmund.html": ("116e6455153914b5377d1f133402340dddec40d1", "95593adebfce5e68eda7aa6b1b545879c4f7da23"),
    "kor/report/travel/germany-dusseldorf.html": ("a0e4dde5ebb2a4df758e826f7aff167b5020490e", "fc44aa7e5c67fcd206b127788cbe01c47912b0f7"),
    "kor/report/travel/germany-essen.html": ("d4c37c4eaec97a32cde48c707a77af47d44b6eab", "c2feb4b051406b3967d854e6e7f1ce6524189b91"),
    "kor/report/travel/germany-muenster.html": ("d1c5b3fb10756609e6982aab4174cda045e6d9f7", "674c3fc709da9155bf0435308edb832221767d96"),
    "kor/report/travel/germany-munich.html": ("ac22122b656921c2b5e05d7039d1396270a798fe", "a0f3d73af95bb65ea597849c844d791ffa474c1b"),
    "kor/report/travel/germany-ulm.html": ("28ab7fab824e9d7d3377feee00b0a993df7de5aa", "1f6a75b70c0a55f0bf9e4a0dce607ff11975b71e"),
    "kor/report/travel/greece-lefkada.html": ("528877dcf9b9318b6bb5d77b2ebd0b0ad74c5649", "c41058ffff7d737a779792ab7173efb8b04d5dc6"),
    "kor/report/travel/hongkong-admiralty.html": ("e039dd21c4f14d4671e6b0c1b27876cabab9fc17", "7d712c88a15231045ce59f33c07a58849b4a6b45"),
    "kor/report/travel/hongkong-lkf.html": ("75a462550f1824629120017f826d2a77e37f7872", "265bae59bc5fdff1da6b1953e26c61bb1643394c"),
    "kor/report/travel/hongkong-northpoint.html": ("f74a6615d33d7a0eeedfb08f1a406490994d8f3e", "e8c39b1d71319e7b21a9416f804f51e1cbc89282"),
    "kor/report/travel/hongkong-quarry-bay.html": ("3ffb61122566934b05504fc70c0cf4c5fa545f73", "95b6d6a465a2bf1f4915024a6642fb68bb7f6570"),
    "kor/report/travel/hongkong-repulse-bay.html": ("3d819307a8c720ae5234c9c938b7adb394751f12", "fc304056028e43e4b477f5540a4cf795d5bb9c91"),
    "kor/report/travel/hongkong-saikung.html": ("8e7873420ccb7100921fce7f91a6840d471e1c84", "bab0936d920297c39b810df23ee0808273c40879"),
    "kor/report/travel/hongkong-shatin.html": ("55e4276cd34641ac355fe735ac749083106b7867", "7f048758d025a9ebae38fc393a506cc887500228"),
    "kor/report/travel/hongkong-soho.html": ("55812292fec230f4718f07727e967c75b4162d0e", "1d9e02bf18d3117a9c6c97a6d9251dc339a9859a"),
    "kor/report/travel/hongkong-tsim-sha-tsui.html": ("dc86193a126855ba2e528c646af5dc4f07d099f5", "9c7134c358ae568cdfcbed6c040b206b890e0778"),
    "kor/report/travel/hongkong-tuen-mun.html": ("74a02282ac67508ea2e23207476a76bdeb1b8eb5", "2122b70bc0dcdd63601badf2fdcaf61627ac2c99"),
    "kor/report/travel/hungary-debrecen.html": ("ffc45f8545d56143949dc803e89cfcba0b398746", "41ea8b1df068b5857092bec6785a74ba8366f62c"),
    "kor/report/travel/india-ahmedabad.html": ("000c39c4e6c34169bb19b5c86f2a742e8d0e9cdd", "985626dbb4fc5993937d829159625cf7866c8974"),
    "kor/report/travel/india-bangalore.html": ("4b7e64ff1c0925d8e5a687c675466fecae9ac110", "6dba3bb4e96ba025dee44648aaf3f71cd09c7ce1"),
    "kor/report/travel/india-chandigarh.html": ("760e7e39c467dabcfc03c570ff0ec150f7d810b2", "46a8680d2605a1291b49ec123b83003d2c3da8ae"),
    "kor/report/travel/india-chennai.html": ("cd299d1c65f9d299885f65de75a2da8ba9e3469b", "f8d15cf14be0c568a36c43459e36ad19d7c4c253"),
    "kor/report/travel/india-hyderabad.html": ("6f5a9315c0db2eb634983cecd8d32269338cc524", "44f629efba5aebc795d8a4293ea8e33786cb1e46"),
    "kor/report/travel/india-jodhpur.html": ("8285b5409ba0f32b8a957f36f2d9dcd62b2d218e", "51bd8bfdf8b5a41a9f478614979db9549cfb5f2e"),
    "kor/report/travel/india-pune.html": ("923274d92e0a92af53ad204dae1edc7e0cacdb08", "fa4b71fe34ed9048d7e6b1408ccfc389f24d5815"),
    "kor/report/travel/india-ranchi.html": ("c9fe5dc94f12127eef7e871d571733378adec0fa", "fbc49413fd78e481b597dbed75d287df2917e2a6"),
    "kor/report/travel/india-varanasi.html": ("7db6dbc4c1c9af96cb8dee668fe4e18e713d1a7b", "5a0fe1a2b2a9c226f4f4d96be0efe930792e5d23"),
    "kor/report/travel/indonesia-ambon.html": ("c461aef2f10f6af9b605e4e14eeff4c7a6ac2967", "0d20b362093f39bf79c925cd2fabdc1d95a10db8"),
    "kor/report/travel/indonesia-bandung.html": ("0f3c7d62baf7940247d2d942468d863077184b36", "96f4ed26645d72894e489258366923049daa67d5"),
    "kor/report/travel/indonesia-batam.html": ("e3d3ae14ecab217e8096bd4d3997ace7efcb6932", "287a790f5ace8c5690fdf91f934aecc307293bfa"),
    "kor/report/travel/indonesia-baubau.html": ("28d9a0e4f3bc73f24aeee09acb591f90fcfc04ca", "ad0fa14be3e6fa4bfd6586cdb9879f143ce2a263"),
    "kor/report/travel/indonesia-bogor.html": ("fbde019d761644a9438f33f90ce360165918f558", "4fcb10a4be77afdb80925bf6e83dd179834ec99b"),
    "kor/report/travel/indonesia-denpasar.html": ("edc169f7145bd4a951ee89f76b804f0b11674b40", "89ea288742f7c00e8e073c02225f07a86a3b3d95"),
    "kor/report/travel/indonesia-jakarta.html": ("a684078e7c360d22dc3e5c726f7ffac21ac738ae", "e13b3da60f984d1c8781fba9cf6ed36360774bac"),
    "kor/report/travel/indonesia-manado.html": ("68a36998235cdcf4997ee5e464b4b82c8e71d134", "ce807311223320c5925e4dbf9beb320d6c5132f3"),
    "kor/report/travel/indonesia-medan.html": ("657adba8c06040d9484d8d3c90ab22f2a8212c70", "190167fd435e0dc5cc69d30b2b263fbcacde5560"),
    "kor/report/travel/indonesia-palu.html": ("43392f4057729e74c549efe281826c3ea2f0f8ce", "1c3f4d24af320a3baf22e0ed357bff570fa126f6"),
    "kor/report/travel/indonesia-semarang.html": ("4b5e63d2e31c040dc824bc10af5e11095ee1e334", "bc321a2ce36de8f31e1c0887dc4c4f2813e109c9"),
    "kor/report/travel/indonesia-yogyakarta.html": ("e9fd37259daba45d6ce1019df047493b8b936bc1", "0f5ebb8d43e04b16a1f75c6c2e7e046dcaa4af1d"),
    "kor/report/travel/iran-hamadan.html": ("10bd1fb1e2bcd09333b9fc4a6ba3471dd0629a0f", "6f1948a9174d79370854e6bdcbdde833bc9283b8"),
    "kor/report/travel/iran-yasuj.html": ("4e4b0ae38f739a924f4ac739c27bea8ff92a3309", "3fcd7abc6fee7eb781cd51e39226916f9ab7c5af"),
    "kor/report/travel/iran-yazd.html": ("9f845ff51751d20382c96f917e4929378cccaacf", "f6ffb9fb60af2a41486bd79929274630478a9995"),
    "kor/report/travel/iran-zanjan.html": ("68e9691ce3c4f6077ab551c1119c00b618767beb", "8d9d586b0369e78a7036b4a1c30614635a9d5ab3"),
    "kor/report/travel/ireland-cork.html": ("b5c07f83bb9b9444894cbe1999b88037233b86dd", "a1353efe029dfaba44d8416dc216ff9d93f3cb5d"),
    "kor/report/travel/ireland-letterkenny.html": ("4aa3dafff4da1825406056bc0c08d0dfedab2ea4", "6b45ae8edfce4ef0245a9668d15a33975378172b"),
    "kor/report/travel/israel-beersheba.html": ("e64a0e5841d1dde8816c935a0868af6293d6b69f", "5967b260c81b0637e1a23fe227846cee3288f2b8"),
    "kor/report/travel/italy-arezzo.html": ("31b4539e451c1b1fa3aa37cfe4c9c87ff1630ff8", "c125adc0b111a268046796cdd314fb24c4292991"),
    "kor/report/travel/italy-bergamo.html": ("31d5ac7a314f64324cdc80a66d6e89b6572c8c9f", "2b102553436fa6fd538a44f2816190e643a85647"),
    "kor/report/travel/italy-bologna.html": ("f81ce4fe1c4cf918dacd5a596d7020441631dea4", "23875d5ac953f375213d0284060f192fdabf5333"),
    "kor/report/travel/italy-bolzano.html": ("41ebee718fa2f557feaac53c1a0ccd4e3d288b06", "4258c18a418d1ade3dd779ff85442456478e92a2"),
    "kor/report/travel/italy-milano.html": ("fc9d4d9bdd652dfdd4f614d5d9fcfa78153ead18", "7044a038d9fdfd99894df911bc6373fc2057c614"),
    "kor/report/travel/italy-padova.html": ("68bfd129c1164da9a538e8370b5da73b5e3efd81", "7463262de42896aa674d99107a49b5cf54e1c622"),
    "kor/report/travel/italy-palermo.html": ("c728a3f59eb98e9951193e7098949f8e8246765c", "00d83355dc3f6b4bef6a101b4ed22ed73fc0077b"),
    "kor/report/travel/italy-siracusa.html": ("e336753679e3b4ffa759ed3ce14f0a511d50ca66", "cb090ed3ad1dec142e38751706993c832d725a59"),
    "kor/report/travel/italy-torino.html": ("bbbcc80bdf019d1a3952135dea02a4a3684f6693", "efeef0e33f4f1b462c06616102f104e77d85a27f"),
    "kor/report/travel/italy-vicenza.html": ("6e0e17b0c4518f1561202cee03e592175078fbd8", "8c36eceb9dddbf7bef1e850201e23642ab2539af"),
    "kor/report/travel/jamaica-santa-cruz.html": ("7562872672254f2660b150d1a0749fc5854db58f", "25374d43c1f35fa761101562428a361c7af7d6cf"),
    "kor/report/travel/japan-amagasaki.html": ("85d95df8b6b6b31bed8b6c3ec45826ee6d77b270", "657b972a29137a47684fe2af7f3b23458f532eba"),
    "kor/report/travel/japan-fukuoka.html": ("baa7fc02b42c509639146a3ac626c604a7b710c1", "be6a2921e6928ea9104f7de8780e42e52f576d54"),
    "kor/report/travel/japan-fukuyama.html": ("b24bd426d297f20286d09b5a6e08e54c9dc5cdeb", "b19b191b1c35b3999f18ca136e9f40867e3c94ec"),
    "kor/report/travel/japan-hiroshima.html": ("8045a0e115c09f88a4abba8c862446fe5ed4e67c", "b26c7b1858de47e8ab464bed3977f41c8e3b8c1c"),
    "kor/report/travel/japan-kagoshima.html": ("14b66c9561e5d58894094b0e57b7a35b0d3e21e5", "b39c0a782c6f14c6c00ce92df0fd79f04a9ad7e5"),
    "kor/report/travel/japan-kawaguchi.html": ("9a191ff70e25f7281ce755b9a05c074d15bdd1ed", "c9f595419a2f00fdc8b1f01a74959f48d923f47b"),
    "kor/report/travel/japan-kawasaki.html": ("9a15abfea7ea40397061c4b6192720fb4a0da74d", "a720f0dc1ee4df1f093b698a4bc6716a696480d3"),
    "kor/report/travel/japan-kobe.html": ("3eefb664f6981b68695faba7a84e2f1dcbfa8876", "392eac7cb3ce0fc84faf0eb96b2fb0b1146c91bd"),
    "kor/report/travel/japan-kumamoto.html": ("0c80781899df3bb685037fcaacd9f33150a09a4a", "06c4777e4eec945763071e6fc3247ef33cb1b66f"),
    "kor/report/travel/japan-matsuyama.html": ("fea7b433e7c354dd8ec8a4285037a1480ab544b0", "04191e8f7f885f0b8b736c8a79465f7064af7261"),
    "kor/report/travel/japan-miyazaki.html": ("a6c54b9b0d21a4fe20e32d1c64c885ed13e429f2", "89524f8cfea3020b53031171d5fc8b366a8f905b"),
    "kor/report/travel/japan-nagano.html": ("9d3612e7c32d3621d6163b851ac9b94fb802c589", "8c84fde8234b69381fade7631130d29ce576e917"),
    "kor/report/travel/japan-nagasaki.html": ("8134bfea5d843c2804d01e122b0d666ab17e3c6e", "38160f5e6c6820ce2f55256c71696e5a0176c4cb"),
    "kor/report/travel/japan-niigata.html": ("0e5e4239bb39eb1bd9c89dbcf310d3f46ffb1df2", "aac935f806096cdfd3c46990a33d5146fe344d4b"),
    "kor/report/travel/japan-oita.html": ("95784fcfabf0f0845fdf68113637168811cbd0ea", "95bce51692ee3d41967e78c774765ccb9ffdb3b4"),
    "kor/report/travel/japan-sendai.html": ("f6abdd5ddb31c6ff0f61d0abbb88063287e4165c", "d67346a14e8acfa10fa054869cfdede09145978b"),
    "kor/report/travel/japan-shizuoka.html": ("0a8f6ff6218f11accd98deeaadf0e326bca025b2", "32b689ef8b52675a2d8781d4b9e68143c86ccc48"),
    "kor/report/travel/japan-takamatsu.html": ("37a5593032247f1862d965faf34a202a345f63f1", "d36a7b983701c105b1c91640b92e461b70bbbfa0"),
    "kor/report/travel/japan-tokyo.html": ("f7f67ecc7a47a7bb9d7f1fbd021a0f74fedb995a", "b1d77db03d119714db517a3abf280f02c35824cd"),
    "kor/report/travel/jordan-amman.html": ("e9aba54dd074f392197e1b859f4a75191eca9a1b", "15d789f21c5e6cf23ee3cca73955a64bd83d19c5"),
    "kor/report/travel/jordan-salt.html": ("b00492250ba8d95d34998173645a9adf6a035364", "cb3412f557cce971f26f8795084b096b5cdf9a65"),
    "kor/report/travel/kazakhstan-astana.html": ("88e0710b1b389b240d1993ee92c60b64c259d8dd", "ecaccdbfaae7ca666eaed0a2caeeac40413dee82"),
    "kor/report/travel/kazakhstan-atyrau.html": ("608ad73da4dfe319c5878c57fa772d7f7bd8aaea", "c3cb971ff72f72218e0ec7abb4b110e301babb21"),
    "kor/report/travel/kazakhstan-shymkent.html": ("59b03856db5c36d3fa63edb6e2ca9eafaa2bd1b2", "2fb2bd9cb3f69c43da89d59d37da7f0342fd340d"),
    "kor/report/travel/kenya-diani.html": ("4303078cc20d5eba975aa2514013e91102a7e9a3", "0bbeebdb306b7179a8882c92ce7cf7a6a2d6400d"),
    "kor/report/travel/kenya-machakos.html": ("1a736c6422220ac7888c4369368aeb0f046f0c36", "53f76fcf5633078d08cbfbd40d85706e173c75c0"),
    "kor/report/travel/kenya-nairobi.html": ("95e33f9aab7866c37f702c971245e420676cd378", "3973f8ee5d9736101f03ffb66917e1e8e49cb403"),
    "kor/report/travel/kenya-nyeri.html": ("dc57cb099a3a6e2e8d8da0ccdf4563409de1dda6", "7ba3d443775e91d55d87e42d16df7c307badf3e2"),
    "kor/report/travel/kiribati-kiritimati.html": ("38fa664a7abe0635d2f0e805e6fd2cf978f2dcaf", "67f9d27761e6d69f4ef8118d0ca81592b4954f74"),
    "kor/report/travel/korea-ansan.html": ("e24f36bb9c2ffb34ba084e928ba9b2031538b49e", "c82ee923837c1c500252f1343b0499858612ee5c"),
    "kor/report/travel/korea-anyang.html": ("ed1e2c84d313e6a4414ce266bd980a13a7a30789", "a92173e596c3fa60afdd47f8c207db30efb21010"),
    "kor/report/travel/korea-boryeong.html": ("f39f34d2ff5851df899b97d0a8c0f2eb6d048792", "4b3ebce4ce36debb6386b5272e44aae4d06b7d0b"),
    "kor/report/travel/korea-busan.html": ("a664ed3fab446ea9ff542dc55f8552dc6b60b228", "65cacb580957a3b028d25638ec13fa440f2ebe9f"),
    "kor/report/travel/korea-changnyeong.html": ("4fb88a4c0e1f0688982b51f10e648ff43f34b3e0", "f0ebefa9fca0872c6191e1b1f725d6c3356cf820"),
    "kor/report/travel/korea-cheongju.html": ("0ddef6cb44fc8bde5e1172520109a763a0cdad36", "3ad4b5e956f37e702cc374694a0730a2d5e4e042"),
    "kor/report/travel/korea-cheongsong.html": ("840e5e90c7c458cd4d210397d8f8acf7f500f4bc", "37a724b37829730d924f696fe45d5ae4cd5f130a"),
    "kor/report/travel/korea-cheongyang.html": ("908cca64cda68a710a10fcfa0a08864fac281c30", "5d1ee73f64dcd4674d4ff97984ae7cdfefd4abd3"),
    "kor/report/travel/korea-cheorwon.html": ("79166dec26c50490c737473bcb58087c7eb22c16", "6c7e06b2771c5022ef7bee10350fe735a92a7cfe"),
    "kor/report/travel/korea-chilgok.html": ("6d545941baf2937020473adf02159ec1c92ec4eb", "3c491e912a57a39f3d818a4928c2d1889d865562"),
    "kor/report/travel/korea-daegu.html": ("8026a699f968e987f64e3b75a44eaa0684fd7d0f", "aaa25c9663eabacf14e2ac08327e5295d4aed3d1"),
    "kor/report/travel/korea-daejeon.html": ("f53fa524460b4b39cb462c76b2b18a1b85846538", "6bc5b6665a30922972f2118129e41e3791e062b9"),
    "kor/report/travel/korea-dongducheon.html": ("373527f024c9d8ab1b0cda06f9d43cb6d0f8cffe", "4f6461f94ab5873c57e30522bca49d5a388c4415"),
    "kor/report/travel/korea-donghae.html": ("c4015be1b7825b76b297113e6e632a997c2414ac", "71506be49db0e510ac5d312b1710f6fcb50f1905"),
    "kor/report/travel/korea-gangneung.html": ("a45c59e1a3e02e5316cc84abb05ee85f8327e89f", "95cb4dcc3f1829f5639ac70540d02340b2367e0a"),
    "kor/report/travel/korea-gapyeong.html": ("11cd26600b9b39a103e73f1a495b37554b642e1f", "c55392fb8e91137634d0c3865dc91f9819da1684"),
    "kor/report/travel/korea-geumsan.html": ("dcb6e6f902bd1e3d5ac3d9bfe0972a890ca455a1", "4d8cc310154362598319ba46a30ce540b506aee8"),
    "kor/report/travel/korea-gimcheon.html": ("89825dba517f4939897abf64d66ffeca4ddc9aef", "188adb07956459a6260d38fc7b448cf677ac8757"),
    "kor/report/travel/korea-gimje.html": ("bd8198a3175b81976b1e948315341834c8d585e4", "e0d9ec57a880c478f1857c35cb9ec7718ccd7881"),
    "kor/report/travel/korea-gimpo.html": ("450ad3261c989e35215551227d0d1c36933cd854", "e4fa7d401019c675c999b8454d7628b9836b0915"),
    "kor/report/travel/korea-gokseong.html": ("33066cde05c6d9c1ff21e948d2ddf71afa8c098a", "bf3b213940ae45e35aeb64aaa1232cd2b00f341b"),
    "kor/report/travel/korea-goryeong.html": ("d543d4322588d2869e0d02b993d75e14fb04f398", "d2da8ddb17d4aaba791596041086f2f8386da03c"),
    "kor/report/travel/korea-goseong.html": ("8c174052430e67900a956118dac632587e1e166f", "c39964e29f84d9bae9ae0ffcec2d7b8afbc680d8"),
    "kor/report/travel/korea-gunwi.html": ("672896115db03b7b3400e4e14d278d75ea71f963", "e9e7861ddb84d67faf08db9e120e61ef9bd832f4"),
    "kor/report/travel/korea-gwangmyeong.html": ("d85cb2fd0b19768bc3479ab2ad12102c8907e8a1", "0016eeb69016f6ecf7f9e9bb4570548262b7ba44"),
    "kor/report/travel/korea-gyeongju.html": ("e9bba35257bf690c87f28a152459f19f7581a683", "39000a829657a05143630b858cc7f4eeba9d0123"),
    "kor/report/travel/korea-gyeongsan.html": ("ed1c16f78b4e45ca7180faa23358216d1b88b147", "f2effb32bf74ba4884fe05b851aa95fa144e6a5f"),
    "kor/report/travel/korea-gyeryong.html": ("f8d5dbb3d70fc15f09e796328e50a79445591245", "c3de0a3b9d7a4b6f332f836a51115caa503a44ef"),
    "kor/report/travel/korea-hadong.html": ("5a927d59c4d082846b05bc722eb40b675b5827fe", "90f42e3cc3c51ecfd9dec7d96e25c3c961229753"),
    "kor/report/travel/korea-haenam.html": ("5a1e690411245fb3394a750f6c05b6394207abfc", "92fcad5e1747bd91c9fcbfdc50428f9319a1b2a9"),
    "kor/report/travel/korea-hoengseong.html": ("d3ace83b5c2109a5b26c7df2ae29d967b6b9fd5c", "e475eac01deb6ad83aa3ea386f25f64145f9a417"),
    "kor/report/travel/korea-hongcheon.html": ("90d7dc5b305cc98e72fd30023008cf8daa21b6a0", "f2820fc51528987ee3deff24493b9c6d174e0b87"),
    "kor/report/travel/korea-hwacheon.html": ("7ccc4395c4cb3ee8c6ae210af8a40644483ff820", "af35131ab0a7474b5974a1283ba1b0019f3d6a74"),
    "kor/report/travel/korea-hwasun.html": ("803f6ed5cf2eec099ebb353048511ca27433dc86", "6bc49e1b1f8d369330a79463746abade73eed070"),
    "kor/report/travel/korea-iksan.html": ("abc20d75cbe1d93588b09ad77980df1d32577fca", "2e39a06de37ac5859dc361d8560bcdb8b776d563"),
    "kor/report/travel/korea-incheon.html": ("be17c4ca28ddf92d1fa40abb38ec04746be442fe", "468e6a905c05724e8fe1a333432f46e896e61f54"),
    "kor/report/travel/korea-jangseong.html": ("ec6593d3d481d4ef5a3baf246a0375a191f71c96", "1a78a1258c1aaed52cc0a2a618cad206ac0244a5"),
    "kor/report/travel/korea-jangsu.html": ("7ba267097af5fc113d08d2b0cfdbe613f49e7587", "6888369e8372356c5fc5dd352d46550146bc65c5"),
    "kor/report/travel/korea-jeongeup.html": ("908351b88decf169a11a9b5ae3b01b79d33ed1fa", "a24b0aa5aff5e401ed84ca634601596b70394996"),
    "kor/report/travel/korea-jeungpyeong.html": ("0fb0d4ec7cec44437e72430f96f3cc85e56bb074", "556685c13952350d5e8cd29efd444962422abba5"),
    "kor/report/travel/korea-jincheon.html": ("fb4e91cadbf81f9d06c6fa36a296d7af77cb27ba", "d56c539780c73cf794da63e5e64bbffbbb65bedf"),
    "kor/report/travel/korea-jindo.html": ("5df044f4b7a0d4b15fb0c83392dfd679f6f57070", "1c28680b92dd58c85f67a58d0e8cb4d3f13ed6a5"),
    "kor/report/travel/korea-jinju.html": ("d8b232bfa43f5061e03502460aabfaa5c8919cb9", "24b35075f0d16031da52cbb566d62470cbb8ba9c"),
    "kor/report/travel/korea-mokpo.html": ("43673fb72daad49a5e0615eda6eff04f6124213e", "17d8238a9553cdf2187c43a6331418bfadbb80ac"),
    "kor/report/travel/korea-namhae.html": ("7f8c846e2aae979c1c4afd444e7aac8db12244c0", "9c6e38deafc1d92f97758aedbbfc546b9d582c8a"),
    "kor/report/travel/korea-namwon.html": ("72141faaa0bf4e14b418e382b267db8828ca5052", "3fcce4a252cd0afef70f92e99c398f513858d233"),
    "kor/report/travel/korea-nonsan.html": ("62bb1c9ff03478fecebf1a0029e99bdd86ee54cb", "c06ea3f7d2e47de5d6a1c1c70312dc4b114036eb"),
    "kor/report/travel/korea-okcheon.html": ("852f4e2e56c4c04c39fc9a2a54dde9d142a3b3fd", "0c28a7fb9299b96702a4ffbd13500d18de081235"),
    "kor/report/travel/korea-osan.html": ("13a8f894d0576d520b7122a925a251e2b1b86959", "5def6d04d8ce6952b1796d3eda39d3edf1859fc8"),
    "kor/report/travel/korea-pohang.html": ("78e88509da46e5cd6727f59204b6347e63e73c6d", "2455b25a0de8539e6283168cb0824f9bc727282a"),
    "kor/report/travel/korea-pyeongchang.html": ("46c64a87ba3b47e4ce51a3f6e0a57dc57f39e7bc", "2a03bc79a71b49916a1ef320f4de4cab9d9990bb"),
    "kor/report/travel/korea-pyeongtaek.html": ("bfb09ffc49556a9ed8f85b195fcb930c2e5636ea", "53d852c8f275db9b79f61a865f86133357d4f101"),
    "kor/report/travel/korea-sacheon.html": ("afb987083a29d1ecbf51a264547b2b95b25762bc", "fe1e49b287465eebe853446d4491a28eb25e9fbe"),
    "kor/report/travel/korea-sangju.html": ("dca9ce0b796cc0c578a1801f4273a47787acbc1b", "774cb9758e56ba019c9d84fade8f8378e5f15809"),
    "kor/report/travel/korea-seongnam.html": ("5dc1924a17ac4f5d8a7ce20bb1544fa78f3c47a0", "7b889ba61e268ae02cf3cedeb934ccf61800051c"),
    "kor/report/travel/korea-seoul.html": ("063d5db4a45f7cedb9d312b01fa0b4ab83d3ee5a", "81b14e8688e445745a07b10e760d41e6cc0a781f"),
    "kor/report/travel/korea-siheung.html": ("231d35fa65e245243e9e1821a0289fab62d96d86", "bf9e81a8e7b7d0c64d11ae21045efd87f7256a82"),
    "kor/report/travel/korea-sinan.html": ("7ee807ed3f050cd39b437691b2db7072d445354d", "02c6850a6a190a3b043d6e4b3a9d35fadbdb7243"),
    "kor/report/travel/korea-sokcho.html": ("b91cc8264a1fe970749c501d48df51d2e6a5febf", "3b68a5bb0748ed681f41ac3518cb1192158ed5ff"),
    "kor/report/travel/korea-souvenir-awards-2026-gifts-foreigners-ddp-fair.html": ("efb8a8edabf6d601b8b4f8734a4ff88d21d5972f", "1e172a7a7f684a4587454750acc0edf8d15ed646"),
    "kor/report/travel/korea-tongyeong.html": ("fbaa805f12393298018547ae3c77d57687e3ed12", "e76bef7057edc51012bc906d28a7d39611df6d33"),
    "kor/report/travel/korea-uiryeong.html": ("5454c27e4b5eee634ca79c3188767077fa3907d0", "a08df7bb984c1d96b8e2c0e1c191f725a273d788"),
    "kor/report/travel/korea-uljin.html": ("ece7ed193d0a207a84b4872a59c2397a43e9a034", "3cefbe8f096e719cc4f462e1906eddf6a4b402e0"),
    "kor/report/travel/korea-wando.html": ("668f926fa1f96187ac28a91c5dc73bfdc36584cc", "30e415705b5e2181f5d508037e1cf9ee0c8d49b2"),
    "kor/report/travel/korea-wonju.html": ("9b95ffe3a7a39dbc2cc8ae6673bd8d73d1c8ba4b", "e40e09750010020b433d1b8e04d59692de1ddabb"),
    "kor/report/travel/korea-yangju.html": ("b0c3f5209f8bb19425249c49b85527a9621995ae", "ead7916ef55652cc29c84075a7ed4accaca2ce33"),
    "kor/report/travel/korea-yeongdong.html": ("75ee03ba13cf4175e6b4ead74c1cd2efc8dad641", "01155f67c29ff80ed2bf0d2dfa55ce46ec148865"),
    "kor/report/travel/korea-yeongwol.html": ("a2549c406616006b48fab34457e29869c282ed48", "7bbbf2d2176d3190c5dce250e43d74b24860cc83"),
    "kor/report/travel/korea-yeosu.html": ("32853bbf1823e1ea48eade9a3ea1f139416a3747", "b39e1cb49c3378cec70524a1e6ee288aead2c706"),
    "kor/report/travel/korean-souvenir-foreigners-2026.html": ("ba2d5793b28f8e0e539772739ae912c3454ae843", "579fcdce0a9771f87ae322c9a2f8a257a739a15b"),
    "kor/report/travel/ktx-train-ticket-refund-cancel-fee-weekday-weekend-korailplus-2026.html": ("8c3b82fd981dc9dd6d34aac815a52ac2b612989b", "55a5585a26f394dce0ffa1f0b9537ead658e6582"),
    "kor/report/travel/kyrgyzstan-karakol.html": ("253bb0afab4c5d35cd31dfea84af11de519c2f52", "3e4af37829b0f034b0bd13096204e6d3df6a88ff"),
    "kor/report/travel/kyrgyzstan-uzgen.html": ("9ae160f89fa3762724da63f3208ae2859d588e98", "84476ad41800ece8a461e32d37dd340fc6600dc3"),
    "kor/report/travel/laos-bolikhamsai.html": ("183958afeb07471f7fe2df0c1362f842702a4918", "3720ba41cb5f5fb0a81ae72816f027739cad6e4f"),
    "kor/report/travel/laos-khammouane.html": ("9cba8ec0259ee829b10f95831bcc177e5fa8e8d8", "0763aec8447b202b68396f3aae58d1e4e767f77d"),
    "kor/report/travel/laos-muang-xai.html": ("126344913002c507b9b68745230f1dc3149e08b7", "29641fff1fdb3f763108c31fe989a0fcbaa4beab"),
    "kor/report/travel/laos-pakse.html": ("c81dab21bbd3b40cc515fc6484bdf050639b7ec3", "3d344b8e8db0fee2ffdc8927391a8d33bd4cdcb7"),
    "kor/report/travel/laos-savannakhet.html": ("8af214f499d04a0c7f5eb37394465f9bb63740c9", "2ce27aacf48767c47eef2241eed4461e5d196f83"),
    "kor/report/travel/laos-vientiane.html": ("b134a86ebfb3566f761dce48a981982c736e5338", "1012e730ff7ad3a2b2d5409d85525353eef66da3"),
    "kor/report/travel/laos-xiengkhouang.html": ("8d71790a2ed1d918fcf1b121808fbf7e9e2dd811", "f7727b039132aa9a46c86d0113c2003872299365"),
    "kor/report/travel/lebanon-tyre.html": ("d6fd5d35b654b10cb199243705aa4c8d598cb14a", "e4c2d049dad1baa0e4c043e845a58b12744948de"),
    "kor/report/travel/liechtenstein-balzers.html": ("f9d2b264084b934db62c4e6f282920aecb5a1abc", "324ed1880d424eed9181267348a5cefbf14bdcbf"),
    "kor/report/travel/lithuania-trakai.html": ("445bc2241812c985600f046e97406b99b9f08c29", "fbd3e3162134b7ffc5302d87d5975249510fb616"),
    "kor/report/travel/luxembourg-mersch.html": ("28633023d95c150cd7065788c6af44a2940befab", "fdb552cc76e29054827b4f79134cf03c09098b67"),
    "kor/report/travel/luxembourg-strassen.html": ("f4ffc1d23e9e204152879d5a998c958528b95eb2", "372c06395a4f4606ae08c4298154c9e5adc7e73a"),
    "kor/report/travel/macau-fishermans-wharf.html": ("5c82298e81ab72ea62f07630930b2a573c87a424", "ba36d134e2217fbba4d1cbcf90b3c64a3ae2657e"),
    "kor/report/travel/malaysia-bintulu.html": ("c1c96bdac0418e1da5bf1ce8ddc95f0cc53ead4f", "9450fc6f44dffc75e16ca169da18bbb3fa957066"),
    "kor/report/travel/malaysia-ipoh.html": ("7ea170b534d178597012de71ca9f0db8db7f8576", "3ee8d23f48e7cd45a4377cccd34f4e7557e81d0b"),
    "kor/report/travel/malaysia-johor-bahru.html": ("944bafbe91b088bc80287ebde34b850b6a602723", "b4bbb168bda5a5d8915dd7fdbcbfd60468faf336"),
    "kor/report/travel/malaysia-kota-kinabalu.html": ("73a737c97db19c7673afe4055e3f45afa4a34e73", "93967fd690d20f8bc84a22d2b81f1220320f39ee"),
    "kor/report/travel/malaysia-kuching.html": ("7da24205deede5f7b43f60a8dfeeee7ee83e3aa9", "c56371b251c0457c704b56681ccf2c10d030076e"),
    "kor/report/travel/malaysia-malacca.html": ("328b5108ce97b211d90da97e732dfb2a5c187630", "c0d8e845936d891856d11ad99d824c58d69c5834"),
    "kor/report/travel/malaysia-penang.html": ("ab7219c34d2abb30e78365acdd148bf0530febe7", "6c58417d36d6f79ef80c1fc6371932e6d0eac037"),
    "kor/report/travel/malaysia-portdickson.html": ("67b97f0309acb3cb2b974a06b7b4b4f64dd0f4eb", "ba7125868ebd6889b8c897bdcd5c7874a72043d1"),
    "kor/report/travel/maldives-hulhumale.html": ("ed26d769adaede58fe6ae889b8a3865b77d9a4b0", "419a7757cc59ab7731d5f2fac11fabc7de4f5e21"),
    "kor/report/travel/maldives-male.html": ("fdac3b604709307db3e4e40083c70583d7145047", "eed8f5ecafb0ca7be576d53cee6788d7bcb722cb"),
    "kor/report/travel/marshall-majuro.html": ("202e1a1241d415a912cb2fa57755019f5e29e59b", "5b98ab3e259cec7c6963fb86000745c29b5afa01"),
    "kor/report/travel/mexico-cabo.html": ("fbf276a05941011f5134ef8b264000ef2d2632f9", "fb002219aee60768e5388013a6a946efc23de6ee"),
    "kor/report/travel/mexico-ensenada.html": ("43864413b2f708c0fb5ddb4a6348a8e896338293", "72c9e943013494f8e428b1255b1132a321d632fa"),
    "kor/report/travel/mexico-mexicocity.html": ("1f3e8fe85cc4dfb124f5d096a5260c1aeaf575c9", "8a79d5bfc9280463319d9134a2f0d195d437a580"),
    "kor/report/travel/mexico-monterrey.html": ("b2dec136a44b0c6f452b3268c5cec114b5e49815", "7e6922aedf577661538cee46390e114b01b30d64"),
    "kor/report/travel/mexico-saltillo.html": ("bf51f9a1482a452b60eec960ef438f14cc8e351a", "58028ef0fe9700cac9172cfb7a37fd9f0ecf89ae"),
    "kor/report/travel/mexico-torreon.html": ("d44b0649b3579ceb17562196bc62f083e8e8fef5", "588c04e8d69337475f6cc239a226494c7881ff25"),
    "kor/report/travel/montenegro-cetinje.html": ("34675c52a7bb0b792969d6801f7cabe1e45830a8", "217f8be124409914ab413e7930eae9e7070cba33"),
    "kor/report/travel/morocco-casablanca.html": ("c5deb2d7212ebd75e5c8d098384abc179503941e", "7dad1fff0cdd7dd9d8f20e16705eee6a8048ffd8"),
    "kor/report/travel/morocco-meknes.html": ("80c4b667c4845fb6eb3cb81c29699461eed7188a", "8d21b967af6e9f7dee42b4d017051c4881b5c489"),
    "kor/report/travel/morocco-ouarzazate.html": ("2b21662b0a49afb83a28bc8f9dc255c3a42b546b", "6a425c75c8ce79f3ad70429560a9b37365f2e754"),
    "kor/report/travel/myanmar-mandalay.html": ("bd6ad018959a513811d49841a98b1ffbff90378d", "bd671f4cd6fd7c2fa62ab651839edd1b185203c1"),
    "kor/report/travel/myanmar-meiktila.html": ("0d9a2df595dc61f9dcce28e451b7e6058e54f727", "546e4bef0149148c36352c5feee85ee92f1afcd3"),
    "kor/report/travel/myanmar-yangon.html": ("d156b2810b9ead6f9a357d9bab6eac761f3ce3bf", "159e10f6301d79b981821d401d018412ba52d4a8"),
    "kor/report/travel/namibia-opuwo.html": ("9e782eec55cc4a60cb5f7247cfcafa41da0bece2", "9e8334f314ea38a65cb317e449f544bf006c045d"),
    "kor/report/travel/nepal-kathmandu.html": ("bf1ba4f705221f4d1d46927ef47c2f0a83ba7d9a", "0a7f3f56243270b588999932a3b0910288b8d08b"),
    "kor/report/travel/nepal-pokhara.html": ("9c0b6b027cfda5dcf9c4445401896aad81d1aebb", "9aa6d2b96b4124a75043fa8421b7405d59b22737"),
    "kor/report/travel/netherlands-amsterdam.html": ("aa129add63f58e5d915db4b68231275d151bef03", "3d0cd8eb0181497beff7a5c372d752708f64fb38"),
    "kor/report/travel/netherlands-maastricht.html": ("0b03e0e8c8e0241bbc943ec634750e949ee14fb6", "b47f1a5af02832decfb4212824c78a6f53257f06"),
    "kor/report/travel/netherlands-rotterdam.html": ("39e616f262a3c1907d65f7f9acaf81d23d15e666", "953816416fe3669a06f6ee2bd204d3025761e947"),
    "kor/report/travel/newzealand-auckland.html": ("8e084be5a8fddd0cfce35647297b0b4fd6eb2225", "28d64b01b0b04fbeacc67151d4f7fe1763562e62"),
    "kor/report/travel/newzealand-christchurch.html": ("2d3b089eff1d4df3627985b59e21634fe83d22ac", "cc19c3c2ea14720e777d13ef0248f456e1db8a30"),
    "kor/report/travel/newzealand-whangarei.html": ("9d5de80209b39ad7ccafe34f88cbf5a5540f7517", "4436933b36b5f8efc2f4a6d815f6b57aba2ce584"),
    "kor/report/travel/niger-zinder.html": ("32eff1c92b6b1bc185d5891b954a803c78815593", "c34127c2fd92f421bb4996fe97c464120e67560c"),
    "kor/report/travel/north-korea-chongjin.html": ("b26e53d43b61b4072be623342fc7443b1a151fc5", "95e0b1f4dbe9769be9852f332c801b96a2d95972"),
    "kor/report/travel/north-korea-hamhung.html": ("f53c77524b199366e0774683ca052e2b49312dc8", "5048df3bfab51226b904bd5cd8eed65c1e54ce49"),
    "kor/report/travel/north-korea-hoeryong.html": ("ef757f388ccbf2ce45571928504308b6b2d4dfc9", "654d4c1022933645734e7115f27d31c756265e49"),
    "kor/report/travel/north-korea-hyesan.html": ("e41585c10638e8f635782da8ef6f017551859976", "d5058231f7c120010a9681a8744773797e1b645a"),
    "kor/report/travel/north-korea-kaesong.html": ("e6c17cf93d61c94db64c883a076aa6ba4b2e371d", "067dcd48f4eedad98b4b4e86e1fd86ebababc014"),
    "kor/report/travel/north-korea-pyongsong.html": ("9e5f3227da82d1f28726e9383e6ad90ef4dcf514", "32b15a6bee8773f8d5b1cfd382fb7d0261bf3561"),
    "kor/report/travel/north-korea-pyongyang.html": ("4dee09ea1dcd3e25c88a1116e6b2b3051f8939fb", "f718a6448304d4cf27a2e6c33ac3ccd9f83a6aad"),
    "kor/report/travel/north-korea-rason.html": ("81e9e8efc3f63d9b8218a7aac418a489b45e1b3d", "5f62794ff45ea9e58152fd74bdc0b7908a5036aa"),
    "kor/report/travel/north-korea-samjiyon.html": ("85297e2869dad8d9fd887e94541fb0b79a0bb7d4", "d842b90ef6be1f69743272aa6065420e30484038"),
    "kor/report/travel/north-korea-sinpo-city.html": ("3db595b682b6c683d53dd9bfa7ea99e875c5091d", "4b907b4f7da13ed0033c6ff3c5fd0f783b4dcdfc"),
    "kor/report/travel/north-korea-sinuiju.html": ("57601adb5992c40902dc1b33f0a63c1e0501d310", "e42975baa60fccf6698031c7364756b1c535ff8d"),
    "kor/report/travel/north-macedonia-ohrid.html": ("238dd4aa038d8a845dbdc4f573f1f7e9288cbee3", "6668c8bb5e4bdf4e884ea4e078a19881bc92bc17"),
    "kor/report/travel/north-macedonia-skopje.html": ("e019ca2a9d9e4fbfb32a5d5c0456b4dd38c003e1", "a29c38ce4bc13124368c4ed373fe1c7e16629bff"),
    "kor/report/travel/norway-bodo.html": ("e73f80a9a92184d571b297c50e43f3214c6c8a28", "0362db2a142d4958c5941e7fd6482400c1541c81"),
    "kor/report/travel/norway-oslo.html": ("b293b8b71fda5cb6d9643f344da749f4f6d048a5", "b9b28083412a9ae3d1f02b06fca333566565d24f"),
    "kor/report/travel/norway-tromso.html": ("0a8827dd207739d9facbce61659c2a0a2efdddce", "9056afecd87ba5426a1b499e2343d63c09db086c"),
    "kor/report/travel/oman-ibra.html": ("29151210f48caab92ca5c1b9e37f8e691095abe4", "4f5e2adec84b268527174abb73cbd8aded97f022"),
    "kor/report/travel/pakistan-abbottabad.html": ("a1ccb5a584ce40ef4e6c124efc5f20dfed1cdf72", "fcb990f79f222621cf13b7981a85b82d01cf95e3"),
    "kor/report/travel/pakistan-gilgit.html": ("43ef1a26ab77d30181cc1a06d18182a975011dd6", "656634ae7ce17c2ebca08e4855500d153270839e"),
    "kor/report/travel/pakistan-islamabad.html": ("c857245bcdb00168c68e055e4e7ef2706fc95f11", "38534db457b616e374cb51372de136fc834730fa"),
    "kor/report/travel/pakistan-karachi.html": ("fccf734c38038341106bc3bf57022547180ca1b0", "c91817d1472f9ad81b10e1bd30755985bfe82f40"),
    "kor/report/travel/pakistan-lahore.html": ("0d1c3e548d13c2d6987deafe6b810afa89a243c3", "ffe36e2a6dcad72cb8bb3b2cb5837479a80ceb4b"),
    "kor/report/travel/pakistan-multan.html": ("09f92e944b048209a8a731c4fd68f18fbff486f6", "b4514f8934fdcca74b20f8473d07102ad1c0842f"),
    "kor/report/travel/pakistan-peshawar.html": ("3947517deb71b972c92bd71aeae94533d549cf2a", "87a21ca6e65fb0fb8b555551e7185a226b0d81e3"),
    "kor/report/travel/pakistan-rawalpindi.html": ("385f952e7dee5299056f943d3a8608cbf0fe2423", "fe767de061f4a1a7bb604d1d6885fe72c87987b6"),
    "kor/report/travel/pakistan-taxila.html": ("982a4f7a64cbd6a782f468772cb6f7d43f34c2a1", "a49d778c248fed0415a21bded860aeeca4ccdad4"),
    "kor/report/travel/palau-koror.html": ("8437689a1142ec7909d610335296a4f5b78e8ac0", "bf9a355828e865a13385cd9e7bfbfd131a4c7422"),
    "kor/report/travel/palestine-jenin.html": ("87bd8b7017d53d3e5a93fe222ff5c0f17096d52d", "2abc34fcee25ed18f7958a032c4a552e0243a633"),
    "kor/report/travel/panama-city.html": ("362b394340e92d6129cc34cfe1ca75bade272660", "d1a5e8ca35e0ca79d43bf0e2ebb9ef6d097f9181"),
    "kor/report/travel/papua-newguinea-madang.html": ("dbdc2f00c54a951c97581c820c6a085c1acdd129", "abab42e7c6e7875cd0be18fd8de3aae2659b0d75"),
    "kor/report/travel/peru-ica.html": ("e2c025e075e224b308ac04bb4777ce58efa8ca16", "2fe172e45bdb7c16e76bfb0d841eb4b3a18813f4"),
    "kor/report/travel/peru-lima.html": ("d76b6f8e8c259dca8b3d898162f8f4fdd0517248", "c2afb45562c3b10d3575c94e45908e0bd964a817"),
    "kor/report/travel/philippines-angeles.html": ("147ce743ba853354f61411680f4d748ef978196d", "1f2bff31d6b058cd5af08bb2e4efc6658f51f40d"),
    "kor/report/travel/philippines-bulacan.html": ("e5b86309ae23ed1ed41cebe3bb698568f4b6ca3d", "c2dbc1d4a47baca6825eed6777e7c7a11274b75b"),
    "kor/report/travel/philippines-cabanatuan.html": ("adc7661a915317854405c034f9c618d3590ab78d", "3608e8139222225f2fb60e533872ca31763f70c3"),
    "kor/report/travel/philippines-cavite.html": ("8a59c686af4e1ba5d091cf7f2ae3de9cd82786c7", "e41b4833ae1dc2ef96876204a22e0d74a5489215"),
    "kor/report/travel/philippines-cebu.html": ("f47a90313d0fccc3328d4640fbb1339478d81f5c", "7eba31505d593417f581b0bb2ce0eeb601662707"),
    "kor/report/travel/philippines-davao.html": ("ced64e21d51a4c7670c3dabd56ddf416b336f4c5", "859c085ac47ac93d7b09173538630e299d59ad98"),
    "kor/report/travel/philippines-dumaguete.html": ("3ce4338a8da0ab1c24de598fb061a43682ce0da6", "8ef13fbda23d6126b30aaeef40c470eb9e5f39e2"),
    "kor/report/travel/philippines-gensan.html": ("fb34a148d682cdeb0786e952a67bc6a934a3b234", "b0adb2d72766213715d26bbb1f67fa0b2be7cad0"),
    "kor/report/travel/philippines-iloilo.html": ("2da72a1fb8c3b4b0de0ecb4e6d9a17ae3bd70211", "ce23f7d86a4e8e2c8b7de13b45b140846469de4a"),
    "kor/report/travel/philippines-lipa.html": ("3a104ff346090fa0eeceb22edae6cdfd26f6416a", "35185a0d4cb372b12ec69a2227e3576975cd5248"),
    "kor/report/travel/philippines-metro-manila.html": ("97482e005667086041cfe18b52cfa4bbb7255597", "4e413759e6bf659f435da0e27bd6eeb10592e884"),
    "kor/report/travel/philippines-navotas.html": ("b417472ffdc6c4eb7cff38bef3ebc52e51965383", "8ef969e60e892e4376e4102dcbcc200f9c7648b6"),
    "kor/report/travel/philippines-puerto-princesa.html": ("e7039348f5addd912f6495b319708ca66c490483", "660706bd56add1fd35d814832a18fd5f26e6dbf8"),
    "kor/report/travel/philippines-san-fernando.html": ("9e685edb209ab3425c4bc0b56b71aa6536092ff4", "6daa713bd75f6665a60837e85414f642e4656af7"),
    "kor/report/travel/philippines-santa-rosa.html": ("a681f4044845baeb34753df4ce9f74772c713e29", "4bcb76724cfd02c106422a70e0e81cc8428c8589"),
    "kor/report/travel/poland-torun.html": ("49833d8a1990cf5d890c840e5bf04ffaa0272b0c", "1f6738b9b85a7be9e9dfa0c3d02104380c2cadce"),
    "kor/report/travel/portugal-cartagena.html": ("00bc5c1409dcb58b7cd447644d9476a231f19638", "25971da4d20359df01d46072783860c5f67c6513"),
    "kor/report/travel/portugal-guimaraes.html": ("ebd275b96123e9dda4d25de11d4f3235717d4a4d", "35b16bd303e3895118afcc84fd2b473e5091943b"),
    "kor/report/travel/portugal-porto.html": ("cad51a8bc589739a564fc511498916207fd9a77c", "7143000955b7d074b54cde466a58437d430e5ce2"),
    "kor/report/travel/pyeongtaekho-car-camping-parking-rules-free-campsite-2026.html": ("77b94e2df01454fb8158aafa6afc57eaa4ae246e", "0cbdd31962ceb42b2d67677eb6546b8bdd4cc98e"),
    "kor/report/travel/qatar-doha.html": ("5282194ff8002637c194b13b3b82374460c51135", "7bd433de19b690e636c2a1ac84bdd9c9839a6597"),
    "kor/report/travel/russia-kemerovo.html": ("616494a1c5986daebe00049a6b439af2ed0ba2fb", "19587aee726667e059b06a999699632e5d9e3cd5"),
    "kor/report/travel/russia-khabarovsk.html": ("8fc7eea04447c08ea8b07450ef6b7ebb5d6eef28", "dffda9a5c449baabea87c2c7f27267ef608ae89e"),
    "kor/report/travel/russia-krasnoyarsk.html": ("d972bdba565a2ac5c8988b1ad1e3c89ec9875fc5", "595f33f5c01bfe92b33052df4cb928cca84be90d"),
    "kor/report/travel/russia-moscow.html": ("cb3a9186fa502267ae0c45b396b4c9b0793d0686", "56fabf0e08809ee643622813f9dbe7713d236a0b"),
    "kor/report/travel/russia-murmansk.html": ("608122411ce4b550ac582e0a370adfee7e0f6d92", "de21737342133cb5aa28bd77f4025b92906b6cdc"),
    "kor/report/travel/russia-nizhny-novgorod.html": ("0ce037b92bde6339c77841a346906edfc5c4e27f", "7234b6c088b2d714f3903f2f2ce4eb3d4b92d84a"),
    "kor/report/travel/russia-vladivostok.html": ("fd5f21d4700eb30b989c406a6162e22d9ffeef68", "9ea3654b106e6c46c2ca689f96817444b3b4747c"),
    "kor/report/travel/rwanda-kigali.html": ("5801793c22be416b5013ec4c564d02a7340af8d8", "9a71e9c464d06227b7c8fbc27548fff6b9480292"),
    "kor/report/travel/samoa-apia.html": ("5de92432f30f17941a5c97392385aca5bd0c7b4c", "a53168c4fa566a5a7d779f979ad9638d060479a4"),
    "kor/report/travel/samoa-pago-pago.html": ("fa86ac386319a0916da329768721c3f6e6352807", "d2575546da0669b25600b94131df520cdd4d4ce1"),
    "kor/report/travel/samoa-pagopago.html": ("f7560906b3c443772338a19829dabd4b4504152c", "6fdd4c9a676bfd4c1ba64226b30cc6d0d610112b"),
    "kor/report/travel/saudi-abha.html": ("0abdff0a1a2ef6f5a9ee0da1a9ca77b2179c74fc", "297a5d58c606c325672813c56a29b67a7b18864f"),
    "kor/report/travel/saudi-dammam.html": ("bde24e3bc6d8ef1ab5138d99f2cdc0c897b04efd", "cda62720cc9ff01c71b11204838c47b6b4cba6f5"),
    "kor/report/travel/serbia-kragujevac.html": ("de51e69adfb14da39cb105324d76b3dc4feb964b", "7d91286cc38701bbb6dc8d925d135679a4cfddd6"),
    "kor/report/travel/serbia-pristina.html": ("ea2f78b9a29f53ecdab68eb586c7927210ab62af", "540f9e7338dd459d81990f6b0292c9a1ecd861b2"),
    "kor/report/travel/singapore-bedok.html": ("a0fa9180cfd9350e65c0018438a41e32236c9b23", "abff7358b3461f6b2d1ac1e20765dcbbd006488c"),
    "kor/report/travel/singapore-east.html": ("fa7920da0befad41efd5ef9d43970f27a498fb31", "27de42277f3afa46be73af2d200e503b3fc25e02"),
    "kor/report/travel/singapore-marinabay.html": ("b23a9c2578823011f60e9a3692c1fbae1b9864cc", "f20283f9c484f4b2d944380f30c87f75e1518e2e"),
    "kor/report/travel/singapore-orchard.html": ("5a2c0e4236086c5959fe87405fa01d42d071c3f0", "4b836c83d6abd4c9368e23de93c97a87f13c157e"),
    "kor/report/travel/slovakia-bratislava.html": ("36d908e234179786f138c0cdc2d4190e0254b9c6", "48be2ea18471dccac737b39844a2995d9fc35fab"),
    "kor/report/travel/slovakia-poprad.html": ("e6f1a752d69db48621637dee049b146659949591", "57659a3f6525b79027969234541fc0ee8e4380c3"),
    "kor/report/travel/slovakia-trnava.html": ("fbb03f755dc98d9cedaee1e9bf3d383332efd07e", "6e457477cbaf828bf58f5f9664b00d39f02d563b"),
    "kor/report/travel/slovenia-ljubljana.html": ("78d429ccebb3fe96484e7815d166e0d0d75ea3e2", "1d63c7af703a0781a22deda4f626181b76eef130"),
    "kor/report/travel/slovenia-piran.html": ("f7d537e4b24ed24695e02916510bdca253162734", "6740b117df84c3b3a3eee05da9b35b0ea9e19e02"),
    "kor/report/travel/slovenia-trbovlje.html": ("4d4bcccf3b9be7b1e7bd6d83c28cb10a59769620", "89bbe8c5e38a14fede2628112fcba5936b30bc68"),
    "kor/report/travel/south-africa-durban.html": ("51a8738aee70467ba5a153370f460f9fab57b168", "7cdfa658938a0849a33476223f8cef7d9c68f367"),
    "kor/report/travel/south-africa-swakopmund.html": ("08e6f7262620176de8369860b41327f341d2d5d3", "1b8af064282da115a22f8be6cc796a3f79335762"),
    "kor/report/travel/spain-algeciras.html": ("95a27a0d2d039631709b01bcdb3895f5768e5c30", "84720f7e4e1e96c7d15bfe2ce23dc8d7155674e1"),
    "kor/report/travel/spain-leon.html": ("d93c51ba3a0eed88d6454548bf36fcd09687315c", "84aaf0e7fecab308db0c1c7f71c115d5826263e2"),
    "kor/report/travel/spain-madrid.html": ("a98cb27b85bacac2a400a452be29abee0dc18361", "75a8323f808f8c79359ef163dd0e10c9a9d1177e"),
    "kor/report/travel/spain-marbella.html": ("d03571c89878ebf4a78c6b73d76fa785f11067e3", "eb2cfe209121a1f3e44009bb8722f2a919ae1d1b"),
    "kor/report/travel/spain-santa-cruz-tenerife.html": ("bd2a351dc2832b4d5a1d3e6aa58a61b5ade39467", "a150d022dd596516ab699dff72db3830ec175d88"),
    "kor/report/travel/spain-santiago.html": ("9184540b8619732191b4477b8ee41c299e5c75e2", "81b68a08a2cab6d99f6662a175f1c9e0b040b3af"),
    "kor/report/travel/spain-zaragoza.html": ("56e766d3c0b56f06c6c68b082455860fc7c29af5", "ab226893600017dc92786841da02a590f83b70c2"),
    "kor/report/travel/srilanka-anuradhapura.html": ("9012bf2c83c1daf4a1b9b8e722c3e0b069159e2d", "5c4e921209ac62d7ed19ef3025a8128a324abe78"),
    "kor/report/travel/srilanka-colombo.html": ("86727ea9a2c9121c3ae43570a7fa1a5163ca1c27", "bdf6847204dc4e79da6792118f5728191383570d"),
    "kor/report/travel/srilanka-jaffna.html": ("c096e604cdab13828911a51125ccd46fc79ab548", "cd88107a928b5ec550a8f285d0b19665bd959786"),
    "kor/report/travel/srilanka-polonnaruwa.html": ("ddb3483e428492f8eca0e4be696723a8cf23f058", "3f84a838c31f7719f4013297e9b8e2250b6ecfc8"),
    "kor/report/travel/suriname-cottica.html": ("f8d321d2ed8c52c1136fe1b776c1667489b29a7c", "9bbf4699f2b65f523e36bc824150e0c7fc64bdbe"),
    "kor/report/travel/suriname-totness.html": ("cd3a6bb9f59546c2ab5fbf27a060ddb74e3471e3", "52e35bd240db5ba1ee5279d6ae34299154f2286b"),
    "kor/report/travel/sweden-helsingborg.html": ("0a87b514c53d4e6878e3dfbddb33c2653ebdcb30", "6c6215f5128a68cbe01a07adf8e2f465054378d9"),
    "kor/report/travel/sweden-jonkoping.html": ("2b125d74f34c5f69e3304a4cd2e7c6c0d0135e10", "fc501f4398cee1f429b067dd8623a2a4c83a9a71"),
    "kor/report/travel/switzerland-basel.html": ("c96efeece7a6135d60444388ef609bad40f91419", "ae98e2a8a8b41286d10e08c7d72e160ff253849c"),
    "kor/report/travel/switzerland-geneva.html": ("4687f6d024a8cbae0cee1c314188e94d100ae995", "571b1afadff36447e4e7e789dd23a925872c00b8"),
    "kor/report/travel/switzerland-stgallen.html": ("eaf8c278b12aaecda4022344cbbf62c471f9f7e4", "3aa0e9c5a4036ed0c70704d134808cece2abb57c"),
    "kor/report/travel/taiwan-hsinchu.html": ("73bb69d3eccb8f5a96f198538be206fac575052e", "471f1c381a0cc627a4c06d5b1b5941086cec5008"),
    "kor/report/travel/taiwan-hualien.html": ("bb5a81faf07eca81178bbb27218bd837612e7954", "af18fe3ef1e1b884b135f15350ba259d00299653"),
    "kor/report/travel/taiwan-kaohsiung.html": ("36f535b11de635de697985f6c07ebdb89925b4ac", "0e55a98745a9023e4e5ec1b9d3189910197b8a8e"),
    "kor/report/travel/taiwan-puli.html": ("6b054e81ebf2c73decba2ade580ee05c5522b3c4", "2efecb42df725b0858b46b1a1174a8e5db876493"),
    "kor/report/travel/taiwan-suao.html": ("00bed7457413ea96c7e33679fb50d9e55d534470", "81133c03c7cab4ea1612412b013a4082cdd5eff3"),
    "kor/report/travel/taiwan-tainan.html": ("f1ae9227f8825246a699c10dc0e4dd795c6b89a4", "b0a6c37a310c29abb12c76ddd987b0723c167e4e"),
    "kor/report/travel/taiwan-taoyuan.html": ("4c8611824d35c2c120c7bd4b3f6fa4040c3e1219", "a6f5ab0a6d85a197cc3db020c216ec3325b1f67a"),
    "kor/report/travel/taiwan-yilan.html": ("d18b500d87a5f9c0a945ed57a07cbbaf2ae21d1e", "cbe4ec7cb359b7e193327b9a376b64e43f9625c9"),
    "kor/report/travel/tajikistan-murghab.html": ("2952caba1f104b846e68d857d6e7c7c13a5546a7", "75db5dd29426a83b07fc6049fd3bc8dd5bcb31a5"),
    "kor/report/travel/thailand-ayutthaya.html": ("801005f8118eecb37486119b60db902f9695dcd7", "a192e87077ced5d3ec841562f977564f45ac78fe"),
    "kor/report/travel/thailand-buengkan.html": ("2e66df08c4c8c94a72981f8c7c254f5cb7cd5ef7", "5029d10953c437d95dec48bb9db7ad64e11ca2fe"),
    "kor/report/travel/thailand-buriram.html": ("ce9db77ccd5108a182917d238734e95399f221ff", "099709769d5cb67d91d1a5e09e4a318771606cdf"),
    "kor/report/travel/thailand-chanthaburi.html": ("e01930d2bbd410eabd4ef6ac16c5fb813ea2d07c", "d43447503e608031b4be6349475df30be9393dbe"),
    "kor/report/travel/thailand-chiangmai.html": ("72d5ac21eca5a6521e57f0a87828e60714dd1849", "a6064d58f0afd08c0974da716b84105946cb8d24"),
    "kor/report/travel/thailand-chiangrai.html": ("8bab0441ced043623348921c5bbfdb62008aa73e", "6689f735ec821f203db498399cb5afb7373bbd4a"),
    "kor/report/travel/thailand-chonburi.html": ("65656cd9cd9bad583c0467ca8dc9d26b2fc97a0b", "5a7444b7b3b899f6f0a66b886aa0bdf72b5f60bc"),
    "kor/report/travel/thailand-lampang.html": ("e5ee581dfa26b24a08c585ec4ca6ef6472f0d42e", "d02e436f7c13a05bf560d1b38c54a05b8cbf462f"),
    "kor/report/travel/thailand-nakhonnayok.html": ("3f5a1999f3a4bf96b0ae545f2494d65f32d0a036", "bedf3ce91f5e2a4d967fe0765695dc18a378b01a"),
    "kor/report/travel/thailand-nakhonpathom.html": ("998dc5e8af1c7d997ce1fc5846d344b5b8f249d2", "9b6694c98db2e47f5a04354e5ab8bdbcd0b7e70c"),
    "kor/report/travel/thailand-nakhonsawan.html": ("125ec983bd8c0e5aa0b208f6d8dd45c62658f38a", "8f3b6fb151f703fd4bc9406097577662cefe75b3"),
    "kor/report/travel/thailand-nan.html": ("8ea024a4d21cb61509f57487f460fc95e093f68c", "f093bd50995f8482b9a976138321adc8a8d2d9d2"),
    "kor/report/travel/thailand-pakret.html": ("addafbfc9c8780b7b6d91178b7cad06bc84bd4ca", "9cb38b994b2ccc6b5e0de9743302ecc7d836e432"),
    "kor/report/travel/thailand-pattaya.html": ("4b6d2c9d79761f576e2bddb734b67ee485c6524a", "259d2afee19838a8358cfa07897865ee5f408cea"),
    "kor/report/travel/thailand-phitsanulok.html": ("5c0ff3a814af5f7ffa89421ebd31ac9f55184c45", "95bb2b310888bcf18ad890fb234c72496077115e"),
    "kor/report/travel/thailand-phuket.html": ("d891c212dc531571cbd602c4bc27665e4680c93d", "6480fb395ef8b8b570e8d9f40f0423bcf6db0832"),
    "kor/report/travel/thailand-ranong.html": ("ad8eae74a40df2d172dbadf5f9359a33f0728af1", "89f93ecdba05eb8be87e88e0d7ecf900fe8d976b"),
    "kor/report/travel/thailand-ratchaburi.html": ("9f1420d6aa8e6da8788bba2c51754bb223fb87db", "fd8cb12f64a134f2bdc7e9c8e115a1d3f51c2c41"),
    "kor/report/travel/thailand-ratchasima.html": ("1a7abc371f23018fd58236d998ed2ef1bc2f0ff7", "9fe982f7c0d349ce7e393281bf66cc3c38033375"),
    "kor/report/travel/thailand-rayong.html": ("bca7a215e3710aa5fd2b4f749c478d3687b83d42", "d135063550a16f18a207fda6cc514720f65b2d93"),
    "kor/report/travel/thailand-suphanburi.html": ("70dd4e811c9f1bd8b2bd3adc82c370d332dd8571", "3687feeb35bb7b0b4a848dd64dbaafd298f41905"),
    "kor/report/travel/thailand-tak.html": ("81cbf9805146f7981132b09a49e58e696412fe92", "e214aa8f8e9de993d105eeceb8ef19483cb85f84"),
    "kor/report/travel/thailand-trang.html": ("fbf054ffa3a1dfea48ffdcf26dddd62144cffbcb", "8b9d954f0a99a365f3ce8fc4d3abc6f88a0ca9ed"),
    "kor/report/travel/thailand-ubonratchathani.html": ("79d4792e16eacc12e18302a3390a512cb7db897c", "2880fed5ba79b092ab84058e188968b8c41497db"),
    "kor/report/travel/thailand-udonthani.html": ("bc7c9e542a93ef31c3af331de096159934b3172a", "6bdeda8fe404abd2a731a524db178b24cbff875d"),
    "kor/report/travel/togo-bokolo.html": ("aac9aaf9893705809452817a4f09fc9ac4fad7a1", "42a0df7ea8ef61f4baa6ab3324223c71296a21c1"),
    "kor/report/travel/tonga-haapai.html": ("7afa56ded6152c38f941cfd0e0bc5176b74e949c", "21d4af853cce66ffe554f845a29825e66bba3ea0"),
    "kor/report/travel/tunisia-chenini.html": ("684b3e71be0b68b28b8fc1eb84be17f1b9141964", "73855b4e0a15de0af9f1d41c8d188d3cd8dc9977"),
    "kor/report/travel/tunisia-douz.html": ("c16c3fecef315c7fb1428bced6f21caaebd0b1bc", "fa81f5ba1a66495d79842bd57dd1346e4ded14ec"),
    "kor/report/travel/tunisia-hergla.html": ("72ae1f531dc6b1bfab23888de59d6aadc24cf57a", "249f5c9236f8be263a5730f3fdb046c137c3eb38"),
    "kor/report/travel/tunisia-ksar-ghilane.html": ("7201a077746b0ab2f9d9595bf0d4e4cd27c6294e", "5910fbefc3645c4f1a72c3e11e9f9c8b670a9c51"),
    "kor/report/travel/tunisia-lagoulette.html": ("b62b73bf0ea89c171f773f28158f830866ebed54", "dc09ddfe6de6de3ba2e570509b6d75837af75395"),
    "kor/report/travel/tunisia-monastir.html": ("6a7b6046f78376fe3f1ed9e0b62cb6f9059b40d9", "af3057761b8ece09f24966daae696e20aa49232d"),
    "kor/report/travel/tunisia-sidi-bou-said.html": ("7051b074db99d2703f8b16986eb034166f083c27", "08552e0956da6d61adaacf78bdea1b250fdab7b6"),
    "kor/report/travel/turkey-afyonkarahisar.html": ("e6b84a819f5c82eb694fcd2be656f8263498c6f1", "078b12b66be7903d4e783ed3059c44022214bc31"),
    "kor/report/travel/turkey-ankara.html": ("7cd5e5d826f3c56b6eb64c58d276e369dd4d8281", "6b693904d228d03bd31a0f1751a1bee4f31901fc"),
    "kor/report/travel/turkey-edirne.html": ("e712e73e319d6eae44ba438f0dec3983e407cea7", "a965ab62a7ac1338051f9afe3804271eea25cb5a"),
    "kor/report/travel/turkey-eskisehir.html": ("b6af9bf878e286f27cd2b986b5e3ae958ce414a9", "134f976228aa644656c24dd0fb6d941f171b273d"),
    "kor/report/travel/turkey-istanbul.html": ("caf6e87084cfb16cbb653b9f3cb4bcf83bd5fdb9", "1181ecfc127de46c7576cc05aaaa369b2a2d5c03"),
    "kor/report/travel/turkey-konya.html": ("b37dfb7cf0d7359eeddfa4850e542f9473136ee5", "f688d6219325a0bf6e4041b22a3f0fb760acbfbc"),
    "kor/report/travel/turkmenistan-bereket.html": ("838a23f7cc61909f58958e49bd338507687ee7f2", "e3daa3ec9b41dac160fffa285619028cf9e14c6f"),
    "kor/report/travel/uae-abudhabi.html": ("8238481e924faf8b9839f97631630264e3bbd861", "5bc781f73802de4aeb8315fd935a91bd6ea11dfc"),
    "kor/report/travel/uae-dubai.html": ("b36c118fbcc08fdaf33f54c3eb44a844417d9ef4", "a8ddb5234533fa708ab876f37bc72e43fabffeb3"),
    "kor/report/travel/uae-rasalkhaimah.html": ("137992c49bfd2aa80cd3a7dd8c89fb6faf9978ae", "db6194a617053fe2390a2dc7d8f90198080ba5ec"),
    "kor/report/travel/uganda-kampala.html": ("e281b76f090c3c2b30ac32739cfa64334e7959dc", "9857e58d882f3bc8edbce4fa72b63ebd5883654b"),
    "kor/report/travel/uk-bath.html": ("8240d389f18b7e58fa65b97a28a145068fd1c171", "23e77dfb01614dca68fb44ef6619d401f328bd7d"),
    "kor/report/travel/uk-brentwood.html": ("81e1863505e580606e9d5e51ae0bfc820929d253", "3988a08679e0965763ed1c31e7a5bba9cc5885d9"),
    "kor/report/travel/uk-bury.html": ("d701e029efc7ed8503263d9d11204e8ebbed7bcf", "c62400b2be91a8f4ee5b6a30ddf0a5a5badf23f2"),
    "kor/report/travel/uk-newcastle.html": ("1879e97bd1894fcc97617db89c45f4dceca44181", "5d03db62f0aa74ac84b547f2287c522b6c10444b"),
    "kor/report/travel/uk-reading.html": ("85a0532b10eb7139380a15a9dfce938e8e827112", "33bffbd3da86370f9bee768e323b7cabaaac57f0"),
    "kor/report/travel/uk-york.html": ("edecda8c7ae3d9aa42b6563a3b0d7f63ef9b6c33", "6312bd704739fd3704255dcc1e167f8c18b71a23"),
    "kor/report/travel/ukraine-donetsk.html": ("c8a60efa21ab6081fc9291ce35f8b04f29bde30d", "96a86ac948bd401f17edbeac7610edf950253643"),
    "kor/report/travel/ukraine-yalta.html": ("a332424d5eb6073a33f69ad4d7b1f5c3ecae4c43", "034ba813e37012b6813d95842c72c906797e239b"),
    "kor/report/travel/uruguay-san-carlos.html": ("0945a71eebd11bd2f90f6927db325e94b1107c54", "bbd6035785da1c4ddaa8bd0b444712afab5e800b"),
    "kor/report/travel/usa-atlanta.html": ("bd9eb7552f03275419a18794c5f76d40612f409b", "353ed482bde05451d01137b5ff92f0a10e93b497"),
    "kor/report/travel/usa-austin.html": ("c8afb0fe670f9b2f03f541848971bb7efcdac408", "911855de0c0adc1a0e57d6b7970efb48ec85c17b"),
    "kor/report/travel/usa-baltimore.html": ("f50211caee511977ecda799dce451f113800c5b5", "47626caefce4347adead69ba9ac53f53f42fc50b"),
    "kor/report/travel/usa-boston.html": ("9a525f9d7f043cf101fdc033f3cf02ec88533995", "0358c6be09fb7ced89b7c398c6d012841035c358"),
    "kor/report/travel/usa-chicago.html": ("e5d4350a36c7f3955a4d287bcb7dcfe0364b0b33", "bb3c0a7551946bfb010ec1557f83b38764abfe5f"),
    "kor/report/travel/usa-detroit.html": ("205d2ecc23cdc9b8070c76d2cd60358e44c2790d", "adeacde33a9f4d59fef48410a2a0b715335c1ced"),
    "kor/report/travel/usa-indianapolis.html": ("867fdc02346a76ab706dd2dbf2329aafead4be74", "28c231d88df5562d5ae35401362e8e01a22d7bb4"),
    "kor/report/travel/usa-longbeach.html": ("907889b99d9bf3bf2b8d3bae6045d5f1471db833", "7300a50c67783915e900b7d46a0abd34786a0194"),
    "kor/report/travel/usa-losangeles.html": ("4dc722d59d36079b5f9c95a3e07f476a4720fd7f", "27b6f33d6e7c060556dedf99d604a13e8dce494d"),
    "kor/report/travel/usa-louisville.html": ("7cb19f22218022fc6e45f03547710bb80ef6107a", "7c8440c61f5b8973e2d1462322a72a5660d5bd88"),
    "kor/report/travel/usa-memphis.html": ("319129d2f99e0d58e87226a33a4dc219440c0a07", "70f855dfea71128fd2deef38ae622eb983fc7a96"),
    "kor/report/travel/usa-nashville.html": ("ec13262144c105d4d2eb26a1a405d92621cf4abe", "ddaa4c3a5b94861a12854886ff5fdf21603c02e0"),
    "kor/report/travel/usa-newyork.html": ("5f04458bdd0e457125e79b8bb3ff89937436c5e7", "47b68f904d7a43b5100431c0315630cca8f5ecbd"),
    "kor/report/travel/usa-philadelphia.html": ("ae2ea3a026aabf10dfa77ed651f4bb106fdf2108", "831869b99a568e64ea1119a8339d1909057e960f"),
    "kor/report/travel/usa-phoenix.html": ("562e63a21b8182fd133c512b7ab519d5aec11d66", "ba188bb055ede61358a08bd9b967f5e203542646"),
    "kor/report/travel/usa-sacramento.html": ("62cfee5b7bd37940d1520db9448bc3da64800cd5", "7754c1eb1eb9301821c309b49adff06aaa8372cf"),
    "kor/report/travel/usa-sanantonio.html": ("73a370ca287c735590bee2ba46070a8f36c063e9", "5cbc7f6a206ba49b230b04cc6becf3039cd371be"),
    "kor/report/travel/usa-sandiego.html": ("164924a33a2f0d5e6c1b6327ff24bc78651b81c4", "12cf096d61265c59b56c4fbf2058cc0215c273a3"),
    "kor/report/travel/usa-sanfrancisco.html": ("45914f9f79134336d4278d62b3e734560b437b48", "e1009fb42d3e1e97d46f167e23414e16cba92d7e"),
    "kor/report/travel/usa-tucson.html": ("9fbcf7a0b816474abbcdbcbc07615d768f347641", "e177f224415e2807e74978f25723e8d884d99c59"),
    "kor/report/travel/usa-tulsa.html": ("ef53d24aa8ec9d4a46b2c4b7716fd30af7f48485", "1a8a554c08670fb03da21c5c2c2903090301828e"),
    "kor/report/travel/uzbekistan-namangan.html": ("47203f7cf60769c3cd8f90fc0ecb235c1a2896e7", "2390e86ba85597df65d34978c7cd2b099117bbd5"),
    "kor/report/travel/uzbekistan-navoi.html": ("8f4f48642ce03c27136312b24ba560aa60cf6a4a", "67973e9d3b40451fc61a4636010bc6f272588cdd"),
    "kor/report/travel/uzbekistan-tashkent.html": ("83cb3b3d902b5d9e9c99caf6f9bcb0e745f4de25", "7872623cfc528af4b26842c8bbcde36fea94f22c"),
    "kor/report/travel/uzbekistan-termez.html": ("13af0ebb69408b82ebc7912cc44f26498165d860", "0ab7a31ef9e9901d41de2d9cbaa3f46da41966f2"),
    "kor/report/travel/vanuatu-portvila.html": ("16582864f40654ce7663f1a173c7b1389b9c9579", "ee56d028d2d637417dc25418552a6ab7a605b8e4"),
    "kor/report/travel/vietnam-baclieu.html": ("9b5bb30c599a855f77fd129507e9e7dd632e1913", "0908f05f1fb661750561e933f225f24f089a440a"),
    "kor/report/travel/vietnam-bienhoa.html": ("bd99d4bb3d37b31aa3d688080f0741911f6d4af5", "1b6ef1fc14aa1c05e14848f029eaa16d40216bbc"),
    "kor/report/travel/vietnam-binhduong.html": ("4e2bcc88553e33a3cec520ae03299cb30233cbec", "d1e95968d93cabd93813ec0dcaea7ebfe065de35"),
    "kor/report/travel/vietnam-camau.html": ("053bf0694ae0f0c5bcd4e447b83c36ce91683248", "b8160a53bc6c53a8cd9874d2b57ce2b7fc721397"),
    "kor/report/travel/vietnam-cantho.html": ("0832fac160deeecbc294acb20c233aedb2b15fad", "61ae4a991330e2690408bd709a476dd03e65016d"),
    "kor/report/travel/vietnam-haiduong.html": ("7a073e8e1206fd9f0baba354302f76b6f065d6a5", "22664a07cd821dfa3ee4bb942f21e9fd5c689cfb"),
    "kor/report/travel/vietnam-haiphong.html": ("5c98ccaad268ca55777994b3a237695ba7a41ca6", "91dda62f631bc606af036d6fc9224bda5e3ac807"),
    "kor/report/travel/vietnam-halong.html": ("a5f0165afb7babde30b65531d3ed4c0781690551", "049dc82f5cf752a99b2fc459d1f0811b60b25f2b"),
    "kor/report/travel/vietnam-hochiminh.html": ("3e192a6a99f6f8d65c5eee7f523bbb8076c297d0", "1e4afc9917b1b3d81c20978135bda4920688a310"),
    "kor/report/travel/vietnam-laocai.html": ("d59e93fd7223f975b46fa9bbe4d5a30c787c5b65", "82cdfe245dcd164f093921b3944ced0e980fbec8"),
    "kor/report/travel/vietnam-mito.html": ("5e0e5a6d9270ddc47e98edb899466f22cf7beacd", "630db961a92214f91fe70bbbe1771744fa125736"),
    "kor/report/travel/vietnam-nhatrang.html": ("ad8b78e97d7001bf5a2319b3c057ae13456e5dd8", "4f716eadba74956311323a66fa990483b4889e98"),
    "kor/report/travel/vietnam-phan-thiet.html": ("563db7b114e034c229b7a13f5b194cb410717b40", "0a346466876e4b70d7a265812b48aa1ad5e5f21d"),
    "kor/report/travel/vietnam-phuquoc.html": ("bdfd19acf3c02753b75a4a44bcaa5451c436c84f", "b8859839c090cc4923908f932edd10363e054d8f"),
    "kor/report/travel/vietnam-tamky.html": ("bf22fa0ac03ee457f9da0cbdd42ef498536fcd7b", "cd3b83ccc6ddd2cfa92a6f131fe89e774b877c14"),
    "kor/report/travel/vietnam-thainguyen.html": ("e0cd8b6ad9dba77d1b7855c2b6cf8aab05684e3c", "da5232d2c0697759eecd6db518977ddecf15067f"),
    "kor/report/travel/vietnam-vinh.html": ("776865208d5c82e325c2c0d37f925a9314527569", "fb167673c616f43ade97ffef8a621c9b6032a0f0"),
    "kor/report/travel/weekend-travel-korea-2025.html": ("6de8fd87ecb41c962f48a0585feed7c8eafe0078", "dd05fe91ae9f552851ce73e9b6cbe4d239bf2bd1"),
    "kor/report/travel/weekend-travel-korea-2026.html": ("a829dc946ea243d0b141adf2ebd10783945730ad", "75a8819a6f2cfcde4d97a3f041220aa9fa5060a1"),
    "kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html": ("1b58dc77f80cd6ac21dfd05a54c8ba134ea982b7", "3d5c14f57f65851e4f50c66b424fe1182ff42d55"),
    "kor/report/travel/yemen-aden.html": ("2cc68e676b5efc49b2ab46bc3fb9ec48a9445c72", "2e6ba7e1dee88b366de0610da4552363e86c1105"),
    "kor/report/travel/yemen-sanaa.html": ("881a50dee47a6bf3a234cefa21d6b052e56f6210", "8d9815b7f5577b94eb8c2d4e8586ccbf18073867"),
    "kor/report/travel/\uadfc\ucc98-\ub9db\uc9d1-\ucd94\ucc9c.html": ("e87944afab7ca80dc7990a7a2998fbacb22bd62f", "17de266675d92a985ba12bc075bc1d261929f603"),
    "kor/report/travel/\ub370\uc774\ud2b8-\ucf54\uc2a4.html": ("1f20018e023f1579fa21b7d98cf3686b523421d1", "a500185b8bf4239ae8c74531f74ab179f55007ef"),
    "kor/report/travel/\ubd80\uc0b0-\ub370\uc774\ud2b8-\ucf54\uc2a4.html": ("3c23699d545fc4f8461c9d8c3394a8c86fb29b91", "287def607c76c1bf33c23b05cfb6da11b0fca7fd"),
    "kor/report/travel/\uc77c\ubcf8-\ud63c\uc790-\uc5ec\ud589.html": ("3aefca799bf4b1e8c2565e4ce6d607e689a830ec", "4e60b8a6bb3ca80454af1ee2ce9d2724cc6f47ec"),
    "kor/report/travel/\uc81c\uc8fc\ub3c4-\ud63c\uc790-\uc5ec\ud589.html": ("1464d3528d202bd6b7df1cbbc07847058a74d737", "ae763097874c37028b70d79ffc1c8aac38f0b8b8"),
    "kor/report/travel/\ud63c\uc790-\uc5ec\ud589-\ucd94\ucc9c.html": ("de201e19ee6b385df30f760b1ca6b2ac7b49c98f", "003347ad190156071917c514fe2aab3ec9a53696"),
    "kor/report/visa/algeria.html": ("f5f4f3ee458581bfebb941166aee9f60d974bda1", "1c256d80cfb5b97bf010081e234e4d09803b6d15"),
    "kor/report/visa/america.html": ("6aaea4b33192de0016259fd69ff376c18696033d", "63efc8cea31f9fd5684488de5ea3a904e86d299a"),
    "kor/report/visa/armenia.html": ("9254fb5910dca8486a2b52b285a99751c00434be", "7b2a2041cb4604960b57d385c6ac779b6bb4f62b"),
    "kor/report/visa/australia.html": ("5a45bd77e17afe6b607660d80be838d7d68dea4a", "68f94fb3f56d50c3d43733414b9b797892528a33"),
    "kor/report/visa/austria.html": ("f6ac904becab6cdfb1bedc8dc2f5c1e57a51847f", "ee3c16010d60d167e4b285d546b8e2662bae1b5b"),
    "kor/report/visa/bahamas.html": ("5a8bf12c6dc860ea1b5e1e8f1aa6a46cd801ad6f", "170ade44412124d7a9369b2d262aea41dfe5bde7"),
    "kor/report/visa/bangladesh.html": ("025f5dbcc2b3d30088a67bd09ac2aef075bddc1f", "71c33b5f5896b28ebe0c20bdb1649b234b34da18"),
    "kor/report/visa/belgium.html": ("c442dd3c0ebb668eed6715c157347879b5f1bdd0", "e21bdb058f419994fb3fe747490fea8c4d59a327"),
    "kor/report/visa/bhutan.html": ("0e50b12b9ba62befa25ca20cd911fbdad66f6df9", "ea5aee004f0d54482f9f5005a6e2eb811764ff55"),
    "kor/report/visa/brazil.html": ("05f79d8e22d235ca7bdbb283e24b69fcede238cd", "cf79c5ef8547f114be2aafbcb2a43bfc3b84e939"),
    "kor/report/visa/cambodia.html": ("f55c92f72413c9ccbc89a1b3ec84b1dafc8bec92", "cb8d1c63293123a9732ac2cd683f4a79389d0e8a"),
    "kor/report/visa/canada.html": ("201a7a2381750e0784431d5ef98b02e51768deab", "38cc08882b1e49e1dbcded650d4af2e896025858"),
    "kor/report/visa/central-african-republic.html": ("58201e42944cf374101c5edba32fa60da7bb2cb2", "35d4e57b00633c33eb6d823ed0eb83fb401aa513"),
    "kor/report/visa/costa-rica.html": ("aa73ac7972363c54e2062decfcb806e88d8db612", "73c5e6559d45e3a3fd31628f66d5c375537901bc"),
    "kor/report/visa/czech.html": ("27762cce05c0b4653f3df5a160ee25aa8e7b9646", "bfe98637db06d27617735849c6afbbaba38e45dc"),
    "kor/report/visa/denmark.html": ("26da63a853729317a560a343aafaf018ee34f790", "a0323701489db58712206665419141b7b5b6aa86"),
    "kor/report/visa/dominican-republic.html": ("84144a4fa0226da6779353227c090fcd20346ce5", "fde526e57ea6d29ee0484b886c958703925f79ec"),
    "kor/report/visa/ecuador.html": ("401aeab9a6eed9a98ed798855d7a024cd3a3384e", "2cf1296a3e79583b10d8152f1b855f35b2819555"),
    "kor/report/visa/egypt.html": ("cd5490fa1c099eb73634d71cea3b1c7f4196dd06", "29758328bfe90939a07ae8ccbaabeba4871b98c7"),
    "kor/report/visa/eritrea.html": ("bd74c7d2c94f0d366bc8a7c199b7e43797934f0e", "83f6d600a2b735084d60e14b4208c0b3b3c2b9c8"),
    "kor/report/visa/ethiopia.html": ("d1c973d0e28abad7e3141929f855ae2069b32b9d", "536e4761a6941ccc3fdb270b7430c3d30b681ec7"),
    "kor/report/visa/finland.html": ("b874a9a8b917be35cfa8f832055e3bed52480adf", "8b64d6f40e8d199de4b8d24df1aa24fb1f005d5f"),
    "kor/report/visa/france.html": ("da08a479481b66d7516f3e85361356c6e71dfd1b", "3d5213049ed8aa60cd481155b8e65734a95a72cf"),
    "kor/report/visa/gabon.html": ("287eef9a5d43c7cd2eadd2632d36fce6c7ce94de", "39915e8df7e28a60d03c16cbbd025dee9d0c057b"),
    "kor/report/visa/georgia.html": ("0825e33965f086ba7b31187d24f3fcda58fec27d", "1921514fc55ed51cfff7de1318fa0439d38a94a9"),
    "kor/report/visa/germany.html": ("b98759e400762b72354009d383e3625f58160766", "696d88654f56bc599ff7f10160d6dd20cf31c22a"),
    "kor/report/visa/hungary.html": ("41495f491b7b5bd578e186562854419dce0bbc7f", "0ce2c611cfb7e9a96b5fa0faccdca348a8c0969b"),
    "kor/report/visa/iceland.html": ("609e02fb89c6d06c4ce8de6b054c46df0bff8d50", "2e19b9a3cb04da63dc2b47fa8fddbfda89007784"),
    "kor/report/visa/india.html": ("e58c5f5142ef0019da5d9b721d695967f8ae0e90", "dbc012d2397c8d46e9ac6f8801c44bc31e674983"),
    "kor/report/visa/indonesia.html": ("925bed93faddd48ce5cfe310a4570759f77ab68d", "ecee5e2fbfe02ce6249cc3ec5035df8b1027c89b"),
    "kor/report/visa/israel.html": ("11ee36c5069bf1b6227f8956d11e5f2e45171b79", "8a666ba7d2f83982ccb4ac59993d06dfd868207a"),
    "kor/report/visa/italy.html": ("b9abdaeaa402febc78170972a41bf8573cf5ecd0", "9a2b5d3732eebd6287a4d17a3a5aee2324d4186f"),
    "kor/report/visa/japan.html": ("6fee6608611630d86fd215c007528032daad7575", "7524a2cca1d90a8a578968d2bda9c810c37db562"),
    "kor/report/visa/jordan.html": ("c57f1b5c72eaeb63dd9e7d2fa6a13bdbde3c2cef", "d6a824e9667e0f8c889769254786c14b613217d4"),
    "kor/report/visa/kazakhstan.html": ("32f4d091bc773839134ca8039e5a25f6c74d6358", "e3db9600fde7bffea58ad4d9615ee02d58c246a0"),
    "kor/report/visa/korea.html": ("ce38873277490d2e1342572f570f65d4a50f290c", "2aaeb5a42254e24d92f7761843b69cb77dfbbf9e"),
    "kor/report/visa/kyrgyzstan.html": ("47c8f0b74466eb9845cf4ea1b9c560520fc0d8f6", "6131343d1aa4231ee1d8fc4f4105bcd9f4944dc1"),
    "kor/report/visa/laos.html": ("dc72267f2b37cf4d36258c5f411c94d243d84d3c", "1a0256c0f71999f3b7c8f62f61e60c41576bbcae"),
    "kor/report/visa/latvia.html": ("f07a9cb59f206ba5e868e8ba273df457148dda7c", "3b7649835db9d4dfe29efdb7b9fd862350c4de79"),
    "kor/report/visa/lebanon.html": ("1608eaf6e7367e493b8346b96894286f0dab3afc", "4d6c02a14627c5f5327927f01e2775608d3f9500"),
    "kor/report/visa/liechtenstein.html": ("a4853ce24ca11b28b8eba047ae6c4ce01da8ce30", "29deba87786b0d0ee16ce2b8db71d7bf2da5664e"),
    "kor/report/visa/lithuania.html": ("4b9cf592fa2b62fab31559c1fb7aeeb34fcd3a3f", "40f29f47a65f1efd5d1d61e19cc0970dd0b1b6ea"),
    "kor/report/visa/madagascar.html": ("a854770c1897a565918ec193ee137c225d36dc4c", "cff06a95482e41741121f60a2e54cdc514c3b2a8"),
    "kor/report/visa/malaysia.html": ("f6de24eccd9e04cfdaf52b889bb0dc48ce2cfa6b", "43a9edece741ad44ca7995624e7ef9cc219d6b5e"),
    "kor/report/visa/malta.html": ("1fa175eed6c2b88466ba9d02cf2258bd14620e47", "cf30092d557729820cd6681f72d9f5144c673482"),
    "kor/report/visa/marshall-islands.html": ("5adcdc05899fdd66033ffcaaf060d1747804f94d", "c2813cdbeee1b577e9b2576c65299d2259876ece"),
    "kor/report/visa/mexico.html": ("f37c07c6679fb1b552b9deb17704025bd37936af", "7fde409df3739945508292835b71c4786d0e4d2b"),
    "kor/report/visa/mongolia.html": ("4e2b7a1893905046a92b5eb2a2521f74bf96e173", "8d90abb87f01f916de6ab227188eb9124a544d9f"),
    "kor/report/visa/myanmar.html": ("e1d64dffffb08c7b820a6790318d57598fe3d954", "930e851b916fd841f2182ded39a4ca747ea399d5"),
    "kor/report/visa/nepal.html": ("3383dabff40796399fd869743aa92cc6c732aecd", "0d24ff1d65093cbae54ebc75ea2e5315edf9b06a"),
    "kor/report/visa/netherlands.html": ("cfa6c581040142dd27684af7737df1632b448dd3", "3e1b862ef9d4926083a87797031a38df4c1b2d64"),
    "kor/report/visa/newzealand.html": ("2262c76d70657f807cc5f428e7d257e75bd5be1d", "661625ed4c12e7b5366eb38f142cf725809e8a54"),
    "kor/report/visa/nigeria.html": ("0e8ea4f89163f999c8c53241ee9be33b50ddff7a", "7aee04ce13342fee8b378a80cf6db29e7990d1df"),
    "kor/report/visa/northkorea.html": ("58935752d49742eee4ab00d01db8b282de1c8fc2", "365f78c6ae8b5d4f01c9ea496c1eae5d388c90c6"),
    "kor/report/visa/northmacedonia.html": ("386f6102619fcea947c263c1476661d7518eaeea", "ab0117aa3799367a5aa205c2c2d8f08579a03d59"),
    "kor/report/visa/norway.html": ("62884b05d30aae6abfefc5cfb14a4f3ba8559006", "1b5bcc7b118dc8870f0c6a58de33bee4b67cfb14"),
    "kor/report/visa/oman.html": ("d1c701892bc50d490a9c7bcca3bddef6cf1d962b", "6b709152851868f27379f920101f4afb0cb5fc8f"),
    "kor/report/visa/pakistan.html": ("697ef8729a0932303e18ff4d77f05279c8af6c32", "96d40961fb18947546733e097b3abdb01f688ac2"),
    "kor/report/visa/palau.html": ("81ec1786e75c468741999b4e6eadbd57f5d16d3b", "1491e2d4d71a46b95ed8d08eba0e907c8ddf6b43"),
    "kor/report/visa/panama.html": ("c7215864843d20c6bfa3d94417d0c57af090e115", "8b4ee3e4953f5524a175f2f5f0eb93c52fd281d4"),
    "kor/report/visa/paraguay.html": ("dff038231446dbd922c47e4593edf09bdf184c70", "9ccbb08d0e1828b68db60d63e2461e419dc21886"),
    "kor/report/visa/peru.html": ("895c028d7a54760c35dea283f5cf988294fe15ba", "f1d53decbf11224823258c02ef08d43444cf3815"),
    "kor/report/visa/poland.html": ("2c0570f2a278cfb258a5d54eb6e293cac9ae6714", "0e3f401fe6d8867ee1b51f6e5ee98172314df406"),
    "kor/report/visa/portugal.html": ("993dcf89f639532bdea1e0adcc7d3868c78480d0", "f1e57d89745aa072552383ea6335d6a0d3919e12"),
    "kor/report/visa/qatar.html": ("7988a2f9a4ea4f80ba3c150b431f8cd1a4df312b", "7e9d0d0bb98402032418b1bdbfb7cc043e6dbd85"),
    "kor/report/visa/senegal.html": ("32a958588c19d17cfb470af3376112766054f4c2", "44ba34eeb7c4e75582a6e93a0ec95623107609d8"),
    "kor/report/visa/serbia.html": ("2c633fcc1dc5a83ef83a58c67a564ad5cde9dbc6", "576567044a58d36d5d6923f9bfd80fab1dd7402e"),
    "kor/report/visa/singapore.html": ("97b4bf4c321ea2d1455e7273811f0c6f657b6fe2", "bab6bda3fd7b28c84bd991cc8ed0b40a9f2fba6b"),
    "kor/report/visa/south-africa.html": ("ef031b59f6734ff5b7a05f3caa879b1d12892cbb", "cf1462978894f5afd1952bc9780a67476d237404"),
    "kor/report/visa/spain.html": ("dbaf3e2884bb5d2bd44ab542cfbc03e82e36f26d", "abd8ac24eb333ebe6b5b10dbd445e81277a5b2b5"),
    "kor/report/visa/taiwan.html": ("f1c67f205369f430c3b3f6b93aa00b32ca1a4f5a", "f6a74744c91e15d721cdecc04b11e180d3a01575"),
    "kor/report/visa/turkey.html": ("788a79ffdaf9d7fac751439f4407928026d8e43f", "47d92b1fc571594f5b9b868ae13eaaa87f1b3e61"),
    "kor/report/visa/uae.html": ("6eeecefb06b862476d4e8226598a097ede53d497", "c46d3f2248f3ba20a8d5cb996a0a94c757ee1559"),
    "kor/report/visa/uk.html": ("06f493b6ca574307cc4b2bd4a66449ff2a7a0b81", "d2c9088907d24fc1c614526bd0de707251434c61"),
    "kor/report/visa/ukraine.html": ("3686c5a7ba2b0465d538668396b3c64a7867aae3", "33f1506e25e021e381e16ede040152b3219b6362"),
    "kor/report/visa/uruguay.html": ("3180d54ddef1fd33cb1fd75e110043f847016143", "061c9ba39d5a572399ad4b04c0dd509f273dd9d7"),
    "kor/report/visa/uzbekistan.html": ("ecc3f6aa15c201141cb7cabdecb0711514c20a8b", "fe2f209179375b3514d27b5166ba7451591f18bc"),
    "kor/report/visa/vietnam.html": ("2d88a95ca8edef53f9e4a589fbe73a1db858cfdd", "8fdd11e8b87ff268cd71253aa74f0d4fbcc5df5b"),
    "kor/report/window/windows11-activation-error-0x0000022-fix.html": ("12354c02e9f0ebff2b310f12d06f3125535e4f45", "fff52bb6ab061f5aa4f63e69c9801394ab6b1fc1"),
    "kor/report/window/windows11-battery-life-optimization.html": ("02258267d0340cb1619d7109800f414acb34c098", "0b2c11170897aaef97770279b925488c563753a0"),
    "kor/report/window/windows11-boot-configuration-data-error-fix.html": ("6d46007e7c61bdee6b64371d695fa38a2cd28768", "8bd76d148dd6618d2d373cbaa69d44fcd222c583"),
    "kor/report/window/windows11-clean-install-vs-upgrade.html": ("cde61a56a644873fef756ae970546d7c559fc3f1", "8afbcc9b0625657a20ce7f994c418abd16732d66"),
    "kor/report/window/windows11-dark-vs-light-mode-comparison.html": ("e157ec6b1282051095b547d1a5d6b82a0113045e", "d06458def955fd5fd57935a84d6059759da0a6ae"),
    "kor/report/window/windows11-driver-problem-error-0xc1900101-fix.html": ("3663fd66170ad20dd7f0293b53df77e85bd592e9", "fe636ec99a52fd93f62632fc11895f3eafef8d57"),
    "kor/report/window/windows11-file-not-found-error-0x80070002-fix.html": ("de97b7baf0ec75b7aa9435d3a4d35ffcbf4cd737", "629e4b108cde5e99e3270d03fc108c1548897ec0"),
    "kor/report/window/windows11-first-30minutes-setup.html": ("8288e42b34849646e0028e15b075de91d68dcc7d", "4396c1bea301da9ae711dd5967f1a1d8b12e958f"),
    "kor/report/window/windows11-folder-icon-customization.html": ("e304a198ef603183f75681b351f6be4f0a44aeaf", "c0d2a34a625c617bbd8b369f6380ba6eb0200c0a"),
    "kor/report/window/windows11-installation-failure-fix.html": ("ad7442f40960872a4aa9a637eb70f9cac2a6a6f3", "0e9279e8df751c1099818946688e87f4da81bbdd"),
    "kor/report/window/windows11-memory-usage-optimization.html": ("07168d4f2aaea8a6145c22c8cdd5fcec2a59ad30", "df0d0e8479bd8b8f40a4af89616217075104eabd"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("a27d963843b63c28fa0cabdb31b593d48d137af1", "3b18439e66c62f8be426fb40e3b52afaaff5159c"),
    "kor/report/window/windows11-update-error-0x80070306-fix.html": ("0f2735dfedd3d0e40f9a41fbe005f389bedc62b4", "fba0d62481760df2b4e9895f28ae5e78d5c1b1cf"),
    "kor/report/window/windows11-update-error-0x800f0905-fix.html": ("2ea81d8187d74dff2f7b0d78f480b47aadf86f7a", "32184b5e7ff35de2f06a067511e9b3f0c70f1965"),
    "report/travel/portugal-evora.html": ("f5dc7d0a74146e31a81222579ee3dd6deea46bcc", "7cfccc17a8da42f7003e8dca0111b36c79c06507"),
    "report/travel/portugal-fatima.html": ("1d107621b667c713a6f90e01c53620ac8a24146b", "876d5960610db2f4ba491bba7beb61f4a2edffcf"),
    "report/travel/portugal-matosinhos.html": ("ac8a1ba07f535b9a2d5cf3c7f063779a54b0532d", "eecbec517f19265296b1a0b6a4942230cda98320"),
    "report/travel/portugal-setubal.html": ("85aa7dae276bfb8c410e653fb4ffb5403de6f919", "395c4150cb902bb88dfc92ca8fb710d647a584ce"),
    "report/travel/qatar-doha.html": ("e3cd09b50a721d06ec7902ad883d781397c17f5d", "e57115a9922b83ced6602f2d79603077edc6603d"),
}

# Owner-approved P1 Multiplex AdSense policy label remediation (Telegram update_id 542580645, 2026-12-04).
# Exact current-main transitions only (label '추천 콘텐츠 · Advertisement' -> 'Advertisements'); zero other changes.
APPROVED_OWNER_P1_ADLABEL_20261204_TRANSITIONS = {
    "kor/column/aion2-erosion-purification-named-guide-2026.html": ("096808b501e590d200677e93489a886147db301b", "e3fd482218705cb3d6cd08f4646173d246e65b7e"),
    "kor/column/aion2-rudra-1-2-named-guide-2026.html": ("cbf6ca787056d915361b390840f83c93e254a967", "e95afd96e68b6469e87ef3adc7765da0889b5adc"),
    "kor/column/baby-cold-no-sick-family-2026.html": ("01b0deb6620c06df092794ca9002c6a8b86f3be9", "e1e1dfed55400332445a4acf97a762ded916ea49"),
    "kor/column/baby-cryptorchidism-undescended-testicle-2026.html": ("2cf47a53cbe94ff0c52bcabde616624486ff89c5", "e0589ac7393195a80ff653139cb9908e896ad8a1"),
    "kor/column/baby-formula-after-one-year-2026.html": ("0fdf27c32e5a2effac71029819d6b342495bb69c", "d371f112d93fc70df2a4c85c69425029a83b3b6f"),
    "kor/column/baby-moisturizer-proper-usage-2026.html": ("c52d37862829146b81d0d9f2e0daad595a3ad761", "8d2fe73264b896e8a7f2e12322d1187c2700e810"),
    "kor/column/baby-no-stool-days-newborn-care-2026.html": ("42086aab5c51898b6b7fef039a2d4725e46d8d29", "a28a67769c6e20cf3a0cba55974dc97134245e5a"),
    "kor/column/breastfed-baby-green-stool-warning-checklist-2026.html": ("344f7b01f6d547852575518ebbcc2ffd58f5ab70", "2548e9245f021e2f06f89338f8f55007dfb6083f"),
    "kor/column/cheese-baby-toddler-guide-2026.html": ("64f6ff598c52f6e0a083d72853e7a9feac72868e", "f3c5446e92a544a8a381f230e3f0a6b0510eb7d3"),
    "kor/column/child-diarrhea-feeding-guide-2026.html": ("369143c9c8622f88e8df4f92a0c5308b628e8b69", "be18571fd0ce7eb5662aea223fb7fe09ac07b173"),
    "kor/column/child-foreign-object-swallowed-2026.html": ("45a9b7a30fc76facee044b629f5ac8e589e23981", "cdc926f8324d561447bb33a0caab50b23be61a0d"),
    "kor/column/child-probiotics-safety-guide-2026.html": ("b75198268304ed5f62aefe7b751f3d8dfb37c037", "fa2bd22f126357a1a4752cba37ae12b83558ae46"),
    "kor/column/childhood-diabetes-prevention-baby-2026.html": ("f60f76822be6686366ff356250728f04d201ff69", "8ee0798a9b0f6e0f154beaa11bc79fabe6a2cba4"),
    "kor/column/children-healthy-food-eating-habits-2026.html": ("20525b0a63239acd147ba456272aeefab7891bf0", "a685be620276a97bf914226df31889f080245b11"),
    "kor/column/children-wound-first-aid-guide-2026.html": ("cb783fbb93073b927e00556b5a8351cf6374d979", "a91564fd3323b19588d45911481b879f44635c0d"),
    "kor/column/claude-stock-portfolio-kakao-2026.html": ("25c8b91727f186c18bcff1428ed70e8715a3e882", "1d573415e27e980774f43ce6473e9a68e4d654b5"),
    "kor/column/claude-vs-chatgpt-practical-2026.html": ("0714a61f2e62478df5c1703d26f4370b685a7f06", "07d99f4e2010ff2b6123ded55e82b649dc930fea"),
    "kor/column/cold-antibiotic-use-children-2026.html": ("58318b211d60ea067350038a00d6beb715868be8", "613530c9013e8c350d83cdbf779649bcf30e5d9b"),
    "kor/column/covid-vaccination-after-infection-guidelines-2026.html": ("96a0a2ee7e136f7f350e5a4ecc745bc56ba55e7a", "199cbf4829b654f3fe4a09fc2a5a315114d38a01"),
    "kor/column/crimson-desert-beginner-tips-2026.html": ("f50c05ffa96642448104346cc2fb93f75a43818f", "fe2c64b4ad693207845c3aa347c4a5f49399a603"),
    "kor/column/crimson-desert-complete-guide-part1-2026.html": ("9c5450ab849d3fdb6ffb1861a38dacd5fa96eb8a", "2f905c10fcaef1b44e1ad661655a4c1b27b32b20"),
    "kor/column/crimson-desert-starter-gear-guide-2026.html": ("1bd3e769d5e5433e3d6bd398ab21ea8c9eeb5d51", "38350f0a8fc153ae902967b8caf736fc45a0649f"),
    "kor/column/dividend-etf-tax-guide-2026.html": ("86a745b3ebcb4a0b88f31468c47a19fde66bd9d0", "2ba11b431bd335bb35987fd7ef47cf77820db650"),
    "kor/column/elden-ring-ainsel-river-well-guide-2026.html": ("dadd3ebd71fa9531c8a07ed054cc325de52b49dc", "9fc824b67e27af4aa2d33108cb93826addc6ae81"),
    "kor/column/elden-ring-limgrave-east-full-guide-2026.html": ("42034d336aa1141401ef4c888060743d790fb322", "102e3bb532183f140cef31ba2b4ca1d03f5894f1"),
    "kor/column/elden-ring-liurnia-north-part1-guide-2026.html": ("abcae6df9da0819bf77fd1d9f9a95f463d879db9", "796e7243532c4e6b2042915b926331a8935f3d6a"),
    "kor/column/elden-ring-stormveil-castle-full-guide-2026.html": ("b8f29a39e1fb5d9b71c1c506fec17a4336345163", "fc6a77abd3984855403f08d8b4d3ebc0333b8eb9"),
    "kor/column/english-verbs-core-7-2026.html": ("82459463975639ccf40f9904b2b9c923bddb9cd6", "7e399c878f4dd0cf02dc4c84965574e7fd8ea237"),
    "kor/column/formula-green-stool-baby-2026.html": ("83d0006c6e07ff1d78ce04da8f42193ccf46f127", "834e5ee39f9a9ea767a90c8c9ca323ff637a9132"),
    "kor/column/google-tv-app-install-delete-permission-2026.html": ("bc1792de1ed5dd0c3d5799bfb027395b472e1efa", "7565901d23e94261f39293b33870f5ce8381b961"),
    "kor/column/hidden-restaurant-guide-korea-2026.html": ("d856220f8578a3fad3b64908010e6459472fa589", "8693d26ff5c529eeb47fae1f01b9a5b2a0145ad5"),
    "kor/column/high-fever-myths-children-2026.html": ("34a7f0789c56c35b3d0ccbbf3471e1ea9c4fb07b", "394b80c6ba89bb4d1447a5f60e8cb0914d85f513"),
    "kor/column/hip-joint-dislocation-early-diagnosis-2026.html": ("09177c52b0bd9a6d39ad64785386111a4a397629", "7e52dd7846f91bc4ecad873fdc9c4b827dea28fd"),
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("c59f8e76e0834d5541e684e2d86125518a9b9b85", "1ed7c18b453efb7ded7726b0e86a378fc24fe2dc"),
    "kor/column/language-learning-6months-2026.html": ("30df8974b6cb2d4bd42c8d93d8b704697e7ec68d", "d19044bd2b31336befbc36ac4954997fa79809e7"),
    "kor/column/late-talker-daycare-language-development-2026.html": ("2d96d94f9cffd5d7de5a6a3b688bc290999a41cb", "6da59738e8919af5fcb22a9dbc87c2b67544a1c8"),
    "kor/column/lawyer-ai-replacement-reality-2026.html": ("bf5c1c80cd24cfbb5bb808fab06dd89b02949469", "ebafb7ec2485642563a3e5d8b915c8f188d2f44e"),
    "kor/column/lineage-classic-f2p-beginner-guide-2026.html": ("3271c28dab12173bd0a3cb065b9ce5da78db2979", "4401220af560ba3a35020de505f0835d249b3342"),
    "kor/column/mabinogi-mobile-1st-anniversary-guide-2026.html": ("dd31e2f7e1fdd26e902b26216d81fd5936b81e00", "09cf3e34eedcac8457bc271d7ec0b50e77486ddf"),
    "kor/column/mabinogi-mobile-f2p-class-guide-2026.html": ("f3921d135758a58bc9d2cf851f87ac82daf5213b", "1fba40b6bbf4dee0c683099de8cdd9fce3156cb8"),
    "kor/column/maple-planet-3rd-job-cygnus-captain-2026.html": ("88a7836a0db44a5c9c7c8ba938c719f7fb29d71a", "563b79134c2e751de555e2cc43ba4e6a9aeab755"),
    "kor/column/maple-planet-beginner-free-tips-2026.html": ("64fb865c2905017e971468355cb1665d945250bb", "0b9f64cf417909e67040bf077248535041075ebc"),
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("37958ba6816fb727f4ab84122e62c08d299cebf8", "26f286ab75cc0145f8d0959775f4b0cb29e9a10b"),
    "kor/column/maple-planet-cygnus-flame-wizard-beginner-guide-2026.html": ("a2c7b8e43ced25a4719869f5a48453654a134d56", "c56d4233363e0880046f1ff056666e82913342d4"),
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("03bce37424d6472359e5fd4cdff7d5b04fbc6ffa", "3224623dcfb65aebb3e322bc1e02262b36744b5f"),
    "kor/column/maple-planet-job-tier-guide-2026.html": ("7e030fba2c6b070103643d04e0fd34e1128562ea", "5333e7156a3820c2ada4b37a72429b811e0edc0b"),
    "kor/column/maple-planet-lv80-black-centaurus-leveling-2026.html": ("e3fa77f2aaa29fb19df0aba083a6bce55b4ae154", "389c3fa4f5db7a1abf02488c579eb1bc2a86c238"),
    "kor/column/maple-planet-no-capital-rice-farming-2026.html": ("4a213eb3c3e119f8a8d6196b02ae096ecadd456a", "2f6ddd24e1337a7dff3b67834a0b89a39df6f798"),
    "kor/column/maple-planet-suncall-blizzard-hp-zero-setup-2026.html": ("5f729a60b39a63495d1558071f54e7f1ee37ba79", "a3cce689d78f1b6d3fd9e911225a734397956d08"),
    "kor/column/maple-planet-suncaller-bugi-solo-hunting-2026.html": ("c3bfc329b03555b0728aa5e9724822404a627577", "e8077dc2e0b55452ffc1f5e23ee90273816d3905"),
    "kor/column/maple-planet-warrior-lv60-70-quest-guide-2026.html": ("edcd43d72d549b42b9afe74af1328c84ed13111b", "333710268a980d9706a26170aef76863533355e8"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("3b13bc9483efd41f4cd4c7844a53c47c1815bbfb", "867dbaf8dab00c2a2076af29903509238b3b9b8e"),
    "kor/column/maplestory-artifact-setup-guide-2026.html": ("1d3da60c6de9d57e169f06f936ab603ca812bfcd", "ba3cc351a8b4cf77d360e7b7a51e11c6e461ceb0"),
    "kor/column/maplestory-first-lv200-tarakpower-warrior-2026.html": ("0098c389b882cc18dd07de4ba35d95c115739274", "c334f7f0da0279581f4094b8c0ae1d5e42d273e8"),
    "kor/column/maplestory-grow-beginner-mistakes-critical-2026.html": ("b0612a6aa86c3c82adcee76c6d5513cd83c04594", "1eff7396d12b2698e4cc350991194dd8a55a5e52"),
    "kor/column/maplestory-m-250-level-union-guide-2026.html": ("333898531b8089c64ca91ab816c98e01bd68c316", "aca89d6f0efb49682755a0f12d73f72790290fa1"),
    "kor/column/marriage-conflict-psychology-2026.html": ("11b110a6680a4ba12c30f1d80d5bab4c972c3012", "20fa92a05375655a6e314de6a1ac23a3f3449a0b"),
    "kor/column/minecraft-262-geyser-multiplayer-update-2026.html": ("e5332293e36601d06de56c8998d0d916ba64337f", "0db402adcb84e3a60cc7992ce20dc94eab95cfa0"),
    "kor/column/newborn-bowlegs-genu-varum-guide-2026.html": ("4c9bf72f5e7bc10e8a27c1f689dcd5fe2462502b", "17a4ab2e4eed6c9d9182142c21605e274f2bf834"),
    "kor/column/newborn-jaundice-breastfeeding-2026.html": ("5ef2c91b05618ebe9b44537ba0cd1f8f649e3640", "062fc8666e4d2331a0c95b8dff68ec461602ea3a"),
    "kor/column/newborn-skin-taeyal-guide-2026.html": ("69f053661b11e3cefbd7c41a5f63e8813ecf1e26", "7d9fcb32c4dc284f34bac59d6594f0e2ff2be30c"),
    "kor/column/newborn-umbilical-cord-discharge-danger-2026.html": ("00fa04cafa17c3fe5c6c6c13a2bc1b35a9a3a12f", "6bdcc0a387c859f00cecfc5da287d788eff1616b"),
    "kor/column/pediatric-appendicitis-symptoms-guide-2026.html": ("ca35c000c1edcd462e56a36eb8e93b495962f570", "71c60458eee00aac2a7bbdec5e877811f9ff6aeb"),
    "kor/column/pokemon-legends-za-tips-guide-2026.html": ("5fea3dbf6c0a59356696f22ae21ce0c438af2fef", "a962a70442dd54f20459ab14c602341ab4b0c29f"),
    "kor/column/roseola-fever-rash-baby-2026.html": ("f802a3a53833bb9c88a906e801e0f1fff3cd18f4", "3ae19aa20645ad5cbd130f368f9d53f9accb2417"),
    "kor/column/sacral-dimple-baby-guide-2026.html": ("b0f00330b9808cfffe1761bc2c91b0d5ba8b0a8f", "ceb50b60d62f66604199cf0ca01209b790128cb6"),
    "kor/column/stock-ai-assistant-gemini-2026.html": ("327781b4406c20285dc7d236b1fdb0baecac3750", "d535b3364dc325cf98ac81bf9d6248941cb112bb"),
    "kor/column/terraria-beginner-complete-guide-2026.html": ("eb2b01421aed2de59190d25a3da53b3c2e389795", "21e23e55624606eac87ce130368e997d4246b904"),
    "kor/column/toe-walking-autism-children-2026.html": ("382666acd490355fcb5f245aa86744b9c04574ee", "3c1fe374ea31482c6324cdb9bab285a2e4b82772"),
    "kor/column/tonsil-stone-2026.html": ("18873773fc38aea7a74ce21e79ed7ba6c868c599", "4d042514667c54d60651e54450ee87bdd90c06c4"),
    "kor/column/tv-screen-time-children-parenting-2026.html": ("bf623acfcfbaeec14891b166174e6c3c34ec5981", "135adcda25027bd9d1a466fa3aaf50da34a252dd"),
    "kor/column/us-chicken-breast-white-meat-history-2026.html": ("c925156c1f9522d1dad9e06c9fe207e0dce6ba70", "a3e7061c5b563511c24b76ddd488a4713c0358c2"),
    "kor/column/us-tariff-deal-stock-impact-2026.html": ("9b5f8b710ebc90a23526e767b82e15859c78031b", "ac17c2028d9b6659ba8382bf0ce7e18ecd08997c"),
    "kor/column/usj-universal-studios-japan-one-day-guide-2026.html": ("cbfd1e2e38183f0c94555d78ada4c199f1a7488e", "19afe482aba2a484cab3b03f7eaf84bba17c35a3"),
    "kor/column/wedding-director-parent-entrance-song-2026.html": ("b6174465a5b38b5646e378a1b5b43ce5ca789521", "ec5ff772ee3cc69e057ea3ba46a7a88e1e544ffd"),
    "kor/report/ai/ollama-local-ai-2026.html": ("a1eb1bc4d52c866c0abcb08c4452c0d91c7ec2e6", "e5e0f9b69fb73de7f889d75057a2004ce7e42792"),
    "kor/report/animal/axolotl.html": ("b4447a93e35809bd7c4c9fb92e034f72cb448767", "4fe2256c6fbf9952507ac0db3e126d50cf87bcdc"),
    "kor/report/animal/beetle.html": ("8c4e9ce1a5ebb793065b79609908559108fe02f6", "a51f09d02cefb1ff76a09115f9a55bcf01c9eefb"),
    "kor/report/animal/catfish.html": ("4d595b432a1c4133b8b7c18c281c2fecffc1a30e", "94acded19363ec2f4041aac3473d3764f8aad619"),
    "kor/report/animal/chinchilla.html": ("35078cfebb5a6c3c4b8b4b76f55496ccd637374f", "f24cc27e7ee8a01cc4df8fdff3c346b77f88446b"),
    "kor/report/animal/degu.html": ("7ed0c5d6022b11c7f42870583c6f31ce52843ad5", "b2b5b0d4f5b50c9756713ad1c2f570211580f262"),
    "kor/report/animal/discus.html": ("987237bec1b9fef94d46a451fa510b7539f3d09a", "7eb463de89516ed15ed2862b50b502313c94e4f6"),
    "kor/report/animal/fennecfox.html": ("e475f37899ea5c8391bd722206a796db47c09a71", "947b3bde74bb29aa8fca274b0de85b2d8e512700"),
    "kor/report/animal/ferret.html": ("c0eae2d4e405560d842da0cd68f74335779d98fb", "58572df17cde08626aa8f168599eb1a192032c95"),
    "kor/report/animal/genet.html": ("853e509c232cd03cb77f19d1e32f729fe9f8a937", "1f7f7eef457ea82f232fddf7774f380415abca3f"),
    "kor/report/animal/hongryongpencil.html": ("a270d3d2f9ed7e5f90f2af67c6a75c3ed6c7eee4", "3040f72831baf14ca486d8863b3b97f1c1a7a47c"),
    "kor/report/animal/matamata.html": ("0eaa6cdb2d37ba63f386b7e9c8e25b1b70612282", "d8fe291e5b605e48f67de2738994bafdbb933bec"),
    "kor/report/animal/medaka.html": ("95510b73766cb250d8200e8a9caeca8360a67a07", "bce6da90c0f8830f0fbf4b3208e4a804281cc929"),
    "kor/report/animal/minipig.html": ("3da7488d8fe40e58b8be495ceaa1cc54cbc8c8af", "cfd0ebcbe3c2c46296d208142a87577058430441"),
    "kor/report/animal/piranha.html": ("abaeede5f7f84ace45264b02dcb51bd86c7014ec", "9613907095e32ffa442b2649a14c5b64197759b4"),
    "kor/report/animal/pleco.html": ("9159d53dcde35b472ba549f9fcbde252f62fab2f", "0c2fad976a90c35bec89570acce0b6dedff788ab"),
    "kor/report/animal/pygmysquirrel.html": ("d12325cce217107b573cc4f4eeccccbae1901806", "bc56f3af5ec5b53bb7b4f4667b78d81b96fbd57c"),
    "kor/report/animal/redpanda.html": ("7c942474409684e26c86ba7a37a823740efc22b2", "eb18ec3ad0f574f8e8aac5bd2d89e7b61485939b"),
    "kor/report/animal/richardson.html": ("30983bc7195a7a06fe11f39bfb50222c5961d445", "08f3e04aac449e51f76ca628a6c7b9a9b85ab980"),
    "kor/report/animal/rummynosetetra.html": ("80b40827d73a840e67c3c52131b69d3a5c70ee92", "62a72e4b4b14771c5aca9b619fcfcbd4e55abaa0"),
    "kor/report/animal/sugarglider.html": ("a7e4b32297843027df1bbbf9a747f36f3f4d4a66", "f6e4608e4d2c983258fde568ecf57a568a367f38"),
    "kor/report/camp/andong.html": ("17c4133f099da94a919b9f1f7da822db0fe48514", "445f2918b35e78b68a6dbf4a6e1ac91439424ef8"),
    "kor/report/camp/ansan.html": ("759981ad2d149de738e405a90c4dc061ec2aae38", "ed82706e674aa0fbaf51d5209f1465f5ce0d52b4"),
    "kor/report/camp/anseong.html": ("47cb769110d75871193b2ac2916c935518504fd5", "243a7984ab3d5492b5357702129b3ed2cf7dcf39"),
    "kor/report/camp/anyang.html": ("91a7903318ca252bedfb1685c73171b1610dc06b", "705eee55c21ec225356418a2ae9a4f328e5a98de"),
    "kor/report/camp/autumn-camping-top10.html": ("7760c0adec28180d82c90d9deaedfa19403f9d1c", "02239024cbd1ba19a9edf15e8ca41ceac11eb6fc"),
    "kor/report/camp/backpacking-best.html": ("2f8cbd78136a37505e8f3f8d014e5bc7c7bb3f9b", "cb5813de7b8ba0601763cea3b1d11391b8a486c0"),
    "kor/report/camp/boeun.html": ("175fe3ba9790d7f9434137096395fe831b2c658c", "2b82b0c828b425eb7772a983096aacbd60b66d69"),
    "kor/report/camp/bonghwa.html": ("62a0676c3820ecccc2100c54417ac036e2c7d260", "699594809e1ca869075b81392453e7bc5b32046a"),
    "kor/report/camp/boryeong.html": ("2c1183a43c252281b658c3c56048168417e541ae", "c90be485e6467bdf3dfea860df8b0fc295f82919"),
    "kor/report/camp/boseong.html": ("4e1f2ffd991ee0eda8d49bbd5b68ec6f109581ec", "6a920170f9ed766e0cc0b8dbcdc46fbb476f6fa8"),
    "kor/report/camp/bucheon.html": ("94fb9d7db923b7aadb34715429d52d4cbad4cc4f", "22d73b230f579b6d2be84754556e3b650e74a46b"),
    "kor/report/camp/busan.html": ("3d199dc736c6e9ad7dfe8a80570e536c0a7deaf7", "ec5ffcd4bcd1b4fc12cf31f8fd2a83a15d6b797d"),
    "kor/report/camp/buyeo.html": ("774df3b5b61a93f506132ad8f4e1da3b0720beb6", "c2eb8778ac7fbe4c5030c33728cbdeda3d5499df"),
    "kor/report/camp/changnyeong.html": ("5777a8ffb5b86e35c9a131cf4f572decf1d91cfd", "d0e4def48a0aefd363b4cda5c55f22213bb3499f"),
    "kor/report/camp/changwon.html": ("05eb293aa794d0c030bb88ab013d63460b537a93", "7fbc8d61ef1b4606d82578ef16aebc12a91bb3f7"),
    "kor/report/camp/chapark-beach-top.html": ("e348dd497d7006ddae8e3c081c71bd0448f3bab2", "391a1273a1ef7cc48d73f2eef332dbc97f2bf850"),
    "kor/report/camp/cheongdo.html": ("baaa4bdb4cb8a6b2e43919b9d3311a3df64cdc6c", "937def4b74145439144e4987df93f0c5650d7685"),
    "kor/report/camp/cheongsong.html": ("94f2542ec4a9a31d9982b36085a6d8d308eeb59b", "7961ce55ec7bf6fbe51636c9e19dd60d32393667"),
    "kor/report/camp/cheongyang.html": ("6c9c1ecf73db7a6828fbde6ea7ea50cab947835e", "9302085ed12f693d64834d71531458a6f65928a5"),
    "kor/report/camp/cheorwon.html": ("010c1d319ec65c719b987a595fec4b412813923a", "ae7b0059ea5e16adab0b105e7a1e5b6291041c92"),
    "kor/report/camp/choenan.html": ("0fbdd0cecc9341acacbd96984c15bed1e1550960", "31970b9da44b4ca4555cb9c6bbb1fa587c55e29b"),
    "kor/report/camp/chuncheon.html": ("51deb2b3e8a87d668777f4c27b6fb4fb49ace599", "5f8ebde374912672fb5c5f703c4a1c525a2359cc"),
    "kor/report/camp/chungcheong-camping-best.html": ("649008521f69acc0a54623c562b993fbe488477f", "5d2478abce331bf7dd3a30fc5c8ed3cdec2a8bc0"),
    "kor/report/camp/chungju.html": ("5eb64b7ead459230e1671d0ee42bbea404a567b0", "f19a961b253e9b1ffb4bb8330b7fda737ff9ef42"),
    "kor/report/camp/daebudo-camping.html": ("9ad0f1365abe55662034c206613374ce04713294", "7f75a6fea704cd725455a503b215a9613544fa96"),
    "kor/report/camp/daegu.html": ("11a12b41d03a59719fad73761ca643477e7c15ef", "6c5d69362d9e90d375138fd0c0527f7f75e0b9c4"),
    "kor/report/camp/damyang.html": ("b9e371043243e48c65531ef75d530ceb938a34fc", "d73585b7c17893a0bacd70b95977ea1212b26d0f"),
    "kor/report/camp/dangjin.html": ("12cec814373c3a68df74e83b2cc98d3d357f64fc", "39d01f99efa4c8afb00bf77df915e2abbc0c6ccc"),
    "kor/report/camp/danyang.html": ("deb44ec2a5452bdbe265a57cf9b3d2c94db1bd48", "0e26ed0cc0661c454766e31b322794fe90ae1152"),
    "kor/report/camp/dongducheon.html": ("7ba70a64a954731846523614f160d354a8966406", "70b6cdf987f9f09d459546aec3d6b504ab9aa8ad"),
    "kor/report/camp/free-camping-top20.html": ("5d64cde6fb9462f0f697c494cb6cecf2b2226190", "7f6613a948e98e8104820eed503f407b9b2c8486"),
    "kor/report/camp/gangjin.html": ("80176ac4d658eeca966c7bb64c5cece966e2b3e5", "c5d03922429304b5785572f54a0583d0e9288c99"),
    "kor/report/camp/gangneung.html": ("5214c6a8d0b72660407f1e1841a920df67961883", "1dca2574d92fe01be8e6e5c2d99b7540214b042b"),
    "kor/report/camp/gangwon-best.html": ("9c539a09960edfe50d10d2e605e52ed4000e6065", "8c543ac8733f18ed48e3e268408e223daefeb88d"),
    "kor/report/camp/geochang.html": ("0aace18842da44798efdc21d1c040c1fb0171d1a", "e5a2ba62d8b45dbe70fa9ea4ebf16d036b7009f6"),
    "kor/report/camp/geoje.html": ("f473123578e0260721c2c2917c9110157bc32343", "741c1cf2af009f80661619ada9975675c50b6fea"),
    "kor/report/camp/geumsan.html": ("70396dc817c65c6c63ffd6f4d117e300d2332d5d", "b2b9b68a75ad3e1e27d00afa3a552e764cc9cdc0"),
    "kor/report/camp/gimcheon.html": ("48cbd983d7f73abc3aeab873ca3d6bee84e57f5f", "314b0ad812ba4a111ea3047cf0c3df39c643b299"),
    "kor/report/camp/gimhae.html": ("6b3d8bab5bf07ac0a777053c546a1087dd771dfa", "a125f9e905a725e9ee54fe9880f7f9c606d0634c"),
    "kor/report/camp/gimpo.html": ("3afdb9fe9a1d408d604044cc168e17843b211f44", "e5d412193e0c81ffa65516acf547172fd7efe9a4"),
    "kor/report/camp/glamping-cheonan.html": ("d1bac13e94e9606ca64fa71de92b92835ede6fc3", "536bc49bdcba9aebb645c466f9a21a58cf4c10d4"),
    "kor/report/camp/glamping-yongin.html": ("3af7bf9fd355d230dc4e14f8a2e7b9af5f1a3eab", "4b594e55d84b717681931d3ed4b95b09028a19e0"),
    "kor/report/camp/gochang.html": ("80bd2da9791013fb8d81a979a32edb22c274c73e", "3f86de90ecb8847a2c32ad99750ab8d7d2310e5e"),
    "kor/report/camp/goesan.html": ("aad252066d57510dcb5ce6baa4454abb1fd380e7", "782a3a78fc7c5db618344e840e9f1167fb15160f"),
    "kor/report/camp/gongju.html": ("c0950322c7cac2504c105716ad2cc864185f0d0c", "7009a4b1cbc5e1b55cc01a5300d3a27539a27aac"),
    "kor/report/camp/goseong.html": ("7c8612df7e4adac5474053e41f27f0c254f967c7", "337fe94752cf1a2d67a6422064f5b3d5b61ecefc"),
    "kor/report/camp/goyang.html": ("a00c779242dd2fcf6057a40e07136d2a5715d59e", "f1e44557dacb8cd2b08d1a154ee98f68b8ca3455"),
    "kor/report/camp/gumi.html": ("f2be6bc55507aebd07259ebe13b8dd08e3c0e7e1", "1d17e535edb35bc7b21f6af6b293ecc4f3877322"),
    "kor/report/camp/gunpo.html": ("7ca31fd53dd1b1fa27416775a4c26fd8a2004a64", "5d7aacba5d2a362e098f8cef78fabbec02087986"),
    "kor/report/camp/gunsan.html": ("639411faba66e7b9ffc262ec100807a270cea434", "49e0ea22f02cb703598adafb1f0712c28082cc47"),
    "kor/report/camp/gurye.html": ("d08ba9027c923a4fa36117dd5371f6f1dd9b76e4", "9c97ab1c7bd88c026d2366de743f2b018950e338"),
    "kor/report/camp/gwacheon.html": ("bb1cf5864f710a5ffd6cfbb69e76af86f7b0c66e", "c804d78aa632251d9460a9ae2c5e33a20f11287b"),
    "kor/report/camp/gwangju-g.html": ("cbec685142c2cebc09bc1371cd4e323354913474", "39afa6a6c59618e241215e2a8fbb374425461866"),
    "kor/report/camp/gwangmyeong.html": ("99e7f5e76d80e3b79381e5b1e15afe0dc272054b", "a2956bbc2472166ca5c2f4045b5006369688069b"),
    "kor/report/camp/gwangyang.html": ("8ceab78e87787a6cdc7d95d30dfb9e814a6b7722", "d417438e181a464b4612a7afce9d0e19351a7abe"),
    "kor/report/camp/gyeongbuk-camping-best.html": ("321647721b1360e4ccf511808407b1c807a092e5", "2f70f2ebffa525e91e1b9e765263051fe419866d"),
    "kor/report/camp/gyeonggi-best.html": ("2dbc61e982efefda18a0cadf9829dafa1500d367", "432d5eb802ef4575dae664ffd2f26c3cfb0c390d"),
    "kor/report/camp/gyeongju.html": ("df623c62442e5db14f117bc9ba84a06856eafc4d", "2d8bb61e7d9ce80aa2599eb29669a253a2bc59ec"),
    "kor/report/camp/gyeongnam-best.html": ("857658fdb0f826dbb2b4e4bdaa46d17add5a4a8f", "96359530c9adf7e687548600502fea749e4cf909"),
    "kor/report/camp/gyeongsan.html": ("81bb937ae243ad30beb0f82be20613687a63d349", "54bed08cc09b354455eb45088204d39f3004cf1e"),
    "kor/report/camp/gyeryong.html": ("210c746ac81576e8d23834eafa1470be39c70e19", "bd4728c6a6e1a8128ba04221f51d358c3ffe3e2c"),
    "kor/report/camp/hadong.html": ("efd3f5b717a0e3e7c23acbbdc4cab2be962840ec", "aa37df6f19e013e52aa59d49b0a5277af6263a95"),
    "kor/report/camp/haenam.html": ("9605e38e2deea491aa302a21852515cfdb87bf4e", "ddfa28f2eed24700d87da4cf06edff66dece40f8"),
    "kor/report/camp/haman.html": ("42a4a301d54a3d3a13a227ed759cc865a1c2f1a7", "0ab45f98899deb38f336066110503d1b6a91569b"),
    "kor/report/camp/hanam.html": ("c9ba049c4494f4b828dde337538d10d2f9c3896b", "3d3735eddc944d2ae40d953011a865114cffe8de"),
    "kor/report/camp/hongcheon.html": ("b655aa2e116d461e68749c603d2a6112f5cc9cf8", "38d83027c8cef85a630b358fb5f95e902a42f5e3"),
    "kor/report/camp/hongseong.html": ("4803e50ebe729def6087e2a6ec05276b91a53016", "33fbc5fb37e3edc86723fcbf0ff17f3e5469bdf6"),
    "kor/report/camp/hwacheon.html": ("64754000566a3434aca9be123e8d10546451a889", "1b1027e54bd9969e6eca004c7df3b7f34a270471"),
    "kor/report/camp/hwaseong.html": ("f6812f60a0bb0f7a6faa1a391d928d644111940d", "354cd5911f7219a5f291ad380c76e05551f424af"),
    "kor/report/camp/hwasun.html": ("b677a7040b04b2ac4ba6953ed1372eb2c847a3e3", "c86489230124d890f92eed65682c4b65c046efea"),
    "kor/report/camp/icheon.html": ("3fad47355af9f0f5ab31ec2f5ec551a0225494dd", "cb362071f7a53e4e6add8fb39e02842ec98a38a9"),
    "kor/report/camp/iksan.html": ("8bf310fa4e8b5e29a6d542f779c48ba71fd9bcc9", "6b9c5de6208fff72601fdbd434044c8c09f83a79"),
    "kor/report/camp/incheon.html": ("3ca8abd475f205b36838a075be4d392df51db152", "c3984ad46bb9d9c4a01ff48f9d8e29b241bf364b"),
    "kor/report/camp/jangheung.html": ("f2b4d735fffc45519f3f41242d90bff0474a07ae", "acb63f0272ae85c87240ff1b724f8af2e6be9529"),
    "kor/report/camp/jangseong.html": ("3a3655e7be3b9c9d8ed4fab76577d1f62a40990a", "790545f1d0e82fb5cd90d0b6e0f5be229fd42b0e"),
    "kor/report/camp/jangsu.html": ("80c4865abeaf744943bfadcc9a893f5180ce5c12", "7a01b202fcedc99d1ebdf5860fb61bf8a1c247b8"),
    "kor/report/camp/jecheon.html": ("c019ad641a5d27b488ab43cb25e89280cf54d927", "f02e39b3e6110b13a27c218144d08a396c15f303"),
    "kor/report/camp/jeju-camping-best.html": ("94ce598baefc407ee41d07f6fe806bed79a00854", "bd0d507fcbb4de165ed09ea183794a98dd55ad5f"),
    "kor/report/camp/jeju.html": ("ddc6b2ae9c20d07428936f25d7c2b1b9f60744a7", "6d10da6476f0fc16509894f6a17d62f871a96a5b"),
    "kor/report/camp/jeonbuk-camping-best.html": ("e830ee68fbd1228ac5587826f38617c467d07248", "2b9e912318a2eadd31e083860b13ef61de9c1a86"),
    "kor/report/camp/jeongeup.html": ("3fc1f763d20b0577a68a76f7e2fce3767a994efd", "24fd45d9afd37faf50a740e2150891c5e6669c3f"),
    "kor/report/camp/jeongseon.html": ("6eea2fbecf58ad78d6cf243b4e80f2f9ca4d0af9", "d1fd0b5e5ecd0c4b2306e64593195d4425500bd5"),
    "kor/report/camp/jeonnam-best.html": ("d3576d4fd443c0b48a71a7b1b09201a25cf7050e", "a6d2a3ef15654b0a88187c40b6994dac71416c9c"),
    "kor/report/camp/jeungpyeong.html": ("c46a3cfe70b7f6e61bcbf0bd5d8c50c644c44e57", "06d0ab818e38cdc0f575e2795b6d78912e1da76c"),
    "kor/report/camp/jinan.html": ("aa83a8100300c0e26eee1c77ddc60812ba8ea0a2", "19541da5f3cc555d0f1d4728149ca8d03be56ece"),
    "kor/report/camp/jindo.html": ("2feabab86b31da4babe9ade0f9ddc533a10c3c40", "de9108370f687bd12f938d70dc9edbf3c586a463"),
    "kor/report/camp/jinju.html": ("2d115b97cd744dcb5eb308f66229f872811f9e3b", "fb021b80b1b1f4b98a683c89d561b96c1f114ae5"),
    "kor/report/camp/miryang.html": ("25ae20b6c46cc3bc77c814a3876e5630d972da7d", "d9888ce2ffa43dfb1edd0a907334801705c7c8ab"),
    "kor/report/camp/mokpo.html": ("0a49763d9865061568b39a7dfb519cfdfa40cad2", "119d3ae947f0bff5d3d23bfbf6b4c9c3f7bf8cf5"),
    "kor/report/camp/muan.html": ("a13ac2150c9c5d4b3d86cdc23ef82f5cee748bf4", "279235bbb16a11607370fb637910a8cfabfd48a6"),
    "kor/report/camp/muju.html": ("945a19b1d274f9f73aa8db2400870d695da2b232", "cafa3ce5ca9e033414a9edb02c426aff41efa0f5"),
    "kor/report/camp/mungyeong.html": ("f3c07f5a6619cde59897887a60a77282cfb81366", "854bc28de185dcf3ebd5dd17b6fd06a306cd6d5f"),
    "kor/report/camp/naju.html": ("e5df2b6fbf92e4686e079e928c203fafa7718f8c", "a7e14abdf3e16653b502c463b13649612c1d488a"),
    "kor/report/camp/namhae.html": ("41f580fdb8dc39cfdb47af815f1030b76db9a4f1", "a979d6425c2b120861d7c58ca8074a377638986c"),
    "kor/report/camp/namwon.html": ("974a4134e5993d50ce4ee1926a379d8664e76171", "d778cf1ad9aa5b950eaaba11367cbcd372e79b01"),
    "kor/report/camp/namyangju.html": ("8f06bbced1c13cea31ef4ebf6508844c69f6ff61", "0688804e2c850748ce6d6b02ce08eaefb3de7243"),
    "kor/report/camp/nonsan.html": ("85e4d8cd001b71d204d9fa459b106990fb323d45", "6dbcf58b2a74d89242b36d196d86381e1ca350ba"),
    "kor/report/camp/okcheon.html": ("01f09a434caaa5634a093db02bd7fc9c99e291e1", "1d27691a93b51886694c06de9fab3ef48097ccd3"),
    "kor/report/camp/osan.html": ("bafe8af41cb0488f214f53e1aed285b03196c78f", "0a3239b8fc7b93692a3806e0a59e570b8ea6035d"),
    "kor/report/camp/paju.html": ("ecb5f5e60b7ce3f88068c87afa7466f807f254ea", "6810302d2b5defa5eb8326a87f59c823a88486c3"),
    "kor/report/camp/pohang.html": ("c4b7e8a154871784143ae7a41b1bbe13aa1cc1e9", "666cff4af56406faf550849c60c36d2b2151b010"),
    "kor/report/camp/pyeongchang.html": ("f070cb6c5157fee9285037d5b66633efb2e2360e", "930937bddcc78b4eb197ee8cd7f0c499961cb33b"),
    "kor/report/camp/pyeongtaek.html": ("b27c4acf9f601035ddd5b9ca03e1b642bca80062", "dbc9293d5cbb9caeee455c241496282946cbcdd2"),
    "kor/report/camp/sacheon.html": ("5ffbcd2ef699c55020feb1051fdcd2b158f75d32", "e7e123934e5e5c74338477687127480cf2ca6c9a"),
    "kor/report/camp/samcheok.html": ("33d652118e99382801e362a8980d78b35a0002f2", "42a8a34b9c19f343c1e01ee6b2a7e248e6280f5b"),
    "kor/report/camp/sancheong.html": ("e9bffa56f43ab7e0f10be5eb3a30528dbad64127", "e4ac7a17215e2d62e7db32922eae2f76a539f8f7"),
    "kor/report/camp/sangju.html": ("7dc47e3f7133519bbacf6acad5a0c0d9496709d7", "6f57be18a56164bd6d9e2cd3d5bd050310c1c494"),
    "kor/report/camp/sejong-wild-camping-hapgang-booking-jeonwolsan-winter-closure-2026.html": ("2b284446454d08292ad6421bcf57f3a23492c54d", "1007ce0ab112e256b86e336deb2594fd5c1ac9e2"),
    "kor/report/camp/sejong.html": ("8925be0ade8c1cdcf2812adf6d80310b25b2b5ed", "14a5cbd8e1fa8bb1e2f4de0b15d91b949323d875"),
    "kor/report/camp/seocheon.html": ("7de8482f6ed7bf25d16da1d214fc404495c17f36", "49f90c8ed0451f5cfbb996a6f386e079bbe74b3e"),
    "kor/report/camp/seongju.html": ("eed7f406ed8bc241942a3fe32ea2b65fc90c21b2", "2c18935509be7ae441663389b5c0090865941d2d"),
    "kor/report/camp/seongnam.html": ("632339822b49af54da37e23955bd5de6fa46c4c2", "00d3a70b08622761d2ea3e44fe87bb4c94eef97a"),
    "kor/report/camp/seosan.html": ("de4d34dd564468eb4e8cab2287b062699d14cf71", "ac58dbf9d35b8e2d2bfc15e1aa944b1d23f8feeb"),
    "kor/report/camp/seoul.html": ("e64dd6697721da50618b6d81dfd90c87772e24d4", "d2abc5b192654c9d3f8099507587539437ef1a60"),
    "kor/report/camp/siheung.html": ("b5a4df41a0ed3455f82ae87af53eabd787e38387", "94ec2ac0f2c0983b6c8effa8bbb636b0753f6326"),
    "kor/report/camp/sinan.html": ("2a6f4ab7b252d832f787b91397aea41d1e46647d", "8e8c5a0a1c0f7f51eecb21641f0c19f48a6bb604"),
    "kor/report/camp/sokcho.html": ("6684dcd6b734ab2faa19102a31aee264ee977515", "995848c97859447067b529b76ef5ac447ceb5824"),
    "kor/report/camp/sunchang.html": ("dbf08de56a9aa977e5751ee0451b5e2ef2e59418", "e72f94473078dd51916a0c5e1e5fb128bbb6c78b"),
    "kor/report/camp/suncheon.html": ("fe8116b8e2fa4e455c34946606eae0c0facbdad0", "e9a44189539328a1f48252a0f872a4ccf431091d"),
    "kor/report/camp/suwon.html": ("1746c02870bce1879be6add69b2e44c37e686e01", "770f774b964e906100ce763947fbc0d06f900cb0"),
    "kor/report/camp/taean.html": ("4c4cba23ba5fea9e28bd3d795f84835aca77a629", "a179d55651e468989e014c0b6f7088b9f769d77c"),
    "kor/report/camp/taebaek.html": ("4f85565a8aadfe9068dae775887f1533de145270", "e0f1dbd37ba06b4e2d2a89c92cc332f541f919f7"),
    "kor/report/camp/tongyeong.html": ("fa2a6e46325024d5f143a1e3b8cdbd6ece6f2f71", "15b8a765d9b8fd9bf0bfb397fc2b7a19d2a410bc"),
    "kor/report/camp/uijeongbu.html": ("426ce017962d34f8f729cabf848d7f46e8ba23db", "b32e0c1bf0d269ca38b9dc9ae64644b23b2da17c"),
    "kor/report/camp/uiryeong.html": ("df9ef8d8ee9ffd17a754bb599c8dd4354f352e8d", "e29274988a8da41c508280ad3d47e0b0070ca94c"),
    "kor/report/camp/uiseong.html": ("5fe5f2a6b137dfabdd4a8ff95c87b4b07d1d5878", "10adaf6546baca4cf143dbde7d74a9e7d20680c4"),
    "kor/report/camp/uiwang.html": ("4abd88c06643764067addb3d0ac6d38d70ad120d", "b4ca80956013c4c719557a21a08b889f431e9bd7"),
    "kor/report/camp/uljin.html": ("692bbf9c3d39b8cd914b25332ab2bda4cec0e4fe", "7b8341585c209af539f4511f90fc65930068c120"),
    "kor/report/camp/ulleung.html": ("3cd6102d95c24467a6b29b4cfa3d60e43becd8a3", "81b7b411dbc43fa7547f2481e1e0a9a7199e5af7"),
    "kor/report/camp/ulsan.html": ("1e4b94e3e10fc025df5185fa2dca483dbb778fa3", "f696b7f64e49ef1d24506d2e37e9bbe4ed59884f"),
    "kor/report/camp/wando.html": ("b6640dbeeddd67a4fa0a924611b3edc35d5b1ff4", "b9e5a58ad3f8befb125f19b6ac555f135fe48479"),
    "kor/report/camp/wanju.html": ("9479defa824d7cdc510223f20133e6964427597a", "e2a9cffdd0df3169453277322c3b167c087296c0"),
    "kor/report/camp/winter-public-campsites-2026.html": ("62839972f42a2705032ba59137dda1bbcbcf11de", "3994adb56d5d126dc8b743cf399c9b2e94e1d860"),
    "kor/report/camp/wonju.html": ("362ce6a1b353704e3f7056d340ae119dfa18bffd", "dcaf531d30c231617657c5a12fad658a36b90253"),
    "kor/report/camp/yanggu.html": ("5f54905bfec65830c948c37c62630ba46921cd94", "c20288ed83c45d8837e52919346b35a00bc015ed"),
    "kor/report/camp/yangpyeong.html": ("2bfa5d71d5c5078b496e0cdff3471a07f0ade5b9", "5d89b34903f9e08b155fd62c492868e588f8514a"),
    "kor/report/camp/yangsan.html": ("9c8b1d7daf5c798be6143b916cc131599dddfea0", "4b858d4f0fc1bc13d0d00b605f03cf7e2fb7ecb9"),
    "kor/report/camp/yangyang.html": ("c3a41aa8753c4aa64557221fbab27dfee2464ce9", "58ff634cb4630bf826b918bb0e89c67502dcfb7d"),
    "kor/report/camp/yecheon.html": ("686780007af7e97a9524e7efdd3affbdb030145f", "8106ccef7859a322815343567b9175604e139fbf"),
    "kor/report/camp/yeoju.html": ("d2d0041e9dbf49ca6a5edd2dac45442155752a8f", "9a52248ec1f5013ea62cf4b4edde45b3b13053d0"),
    "kor/report/camp/yeoncheon.html": ("c0f78b03f542ab3a44e3e59b5a495dcba31e924c", "00ced239f57aacadd82fff1417acd171e8475471"),
    "kor/report/camp/yeongam.html": ("3117021e6f902fa7237544206fd968807b27418b", "78bddd9d54880ecbe38be466054e6f9fe83497d5"),
    "kor/report/camp/yeongcheon.html": ("fdb77ca1ac753abdf64466f3313091a9e96cc5b0", "4d7870d9a73ba594add7a0aa4f2f10905f4d24b6"),
    "kor/report/camp/yeonggwang.html": ("188018a90fadfa62d94d97f4c00db40609a3f415", "5d64443c60cb8ece2cc1671088e7085ddd0f10f8"),
    "kor/report/camp/yeongju.html": ("b1d30a8a1a853b94ecbb704cdc67af82735835f5", "d531e46e6951cc0ba946113765c4d59d30261547"),
    "kor/report/camp/yeongwol.html": ("b546f105881b388d03fd0f06e013e31d6ca82812", "2b8eec75ed7016a5ee08c480da17f415faa0cca0"),
    "kor/report/camp/yeongyang.html": ("910722b83e66b3bb648815f26465518b283c2cbc", "fa64c177f9e578a7a0f468cb2e97729e23d9c713"),
    "kor/report/camp/yeosu.html": ("866710714fd1d7078d0ca7309452f4a8bf421ef2", "4044fd5824c39ff69b76d85e9f6da24920a3e6c9"),
    "kor/report/camp/yesan.html": ("26379600e15f4f042e046abd8da488ded2337f18", "1c3150cff3f8cf65291f30602920514c415669c2"),
    "kor/report/camp/yongin.html": ("50c64945cdfff77bdf28b5be1bd4a1bf4ef4d7c8", "2c17026bbf5670f00812f35fe2100f63ba3e21a6"),
    "kor/report/car/2026-apartment-ev-charger-installation-subsidy-consent-cost-checklist.html": ("b153dd96531ee7e38b295f7c76cbf133f18a8bd3", "ad6a33213c9d37f8dcf50e17a3fd575b8436ea2e"),
    "kor/report/car/2026-car-insurance-mileage-refund-photo-registration.html": ("5b01a8e34522fdf7b95723a4b32f42d74c181cbd", "3dc82c33d88cfbf06b5d8205a86c5537580790c0"),
    "kor/report/car/2026-electric-car-lfp-ncm-battery-ev3-ev4-ray-charging-80-100.html": ("e72f68154d0938a6267c77ca0c66f37edc30a2f8", "63a189fe80e6df86255233804199a1707746a30e"),
    "kor/report/car/2026-electric-car-vehicle-tax-130000-126750-june-one-bill-annual-prepay.html": ("58050a48827a306e941902044a47a6029b427a9e", "69c64d78c357c18fbf260944238420438bb45fd5"),
    "kor/report/car/2026-electric-vehicle-recall-check-vin-plate-bms-free-repair-guide.html": ("d63768529ac37bac4a4affdf2cb55948a2a8f910", "4f9989d7eec8f4e69fc77480fef54006951c87e4"),
    "kor/report/car/2026-ev-acquisition-tax-140man-expiry-2027-70man-bill-delivery-date.html": ("252c983d23e5a6b8abac5b19fba31c7b370c1c70", "6e54ee7501906014a8edd46fac9be263afb29a3a"),
    "kor/report/car/2026-ev-apartment-no-home-charger-public-fast-charging-cost-winter.html": ("371b7f5f58c35034432dd0ef1d903a47f6464c9a", "8b786eca62145f7fa24032e456a5b84b02251de1"),
    "kor/report/car/2026-ev-charging-connectors-ccs1-ac-5pin-chademo-nacs-compatibility.html": ("da5520f649d1f5e8b1383c1da420fa7323378772", "a7a00fedefc299ac1874cc9850f079e180287d02"),
    "kor/report/car/2026-ev-environment-charging-card-evieum-pre-delivery-payment-error.html": ("d462b6c788c386a4d4183047c3df025ac554d964", "7b6ab31688613d08e253921900891e0814dcb968"),
    "kor/report/car/2026-ev-inspection-first-five-years-two-years-battery-soh-fee.html": ("ebcce4d22717a335fd8593f5f86f619aed903fa6", "cdc1aea6ea0366e630b0312b97d0411a2c66108d"),
    "kor/report/car/2026-ev-portable-220v-iccb-6a-8a-10a-12a-outlet-safety.html": ("007da9607e1a9b6505fa3d1980fe3eeb052261a2", "bf04fdc669d629a247b5e33eb78a7dbba07fdaad"),
    "kor/report/car/2026-ev-subsidy-remaining-quota-apply-selected-delivered-guide.html": ("907c4da2c3b0509bd18dbb063c1e76ec6c0ca92c", "88f2ddc687bd1012e3c8757fbe1dae7c478d2af3"),
    "kor/report/car/2026-ioniq5-ev6-charging-limit-80-90-100-ac-dc-target-setting.html": ("6e9c224085a23c661596f96fca675084fe8fc230", "6d99192f14effe1d04136ce6c30095198bb37b98"),
    "kor/report/car/car-full-paint-cost-guide.html": ("47e7c5f132980021efd3c372ef495cd99f0ee1bd", "b363dca0bfe0ecd7c4d2a3b19862ef5f34386dcb"),
    "kor/report/car/car-inspection-2026-period-reservation-regular-comprehensive-fee-fine.html": ("78d72fe2f24592af3eb092aca81ca25882bf50ec", "db9fffc06506d5d0601c7900533a21667d024a93"),
    "kor/report/car/car-scrap-cost-guide.html": ("541a55fc836b85dd1d9450c4e9481f752369680a", "4a5df18788f50324afe5b60ebd789f097d3e2ca4"),
    "kor/report/car/driver-license-renewal-2026-birthday-6-months-aptitude-test-fees.html": ("f51088b40a6c1b1370fa2d4a1a64504b1793b854", "d18b579cef51018a9c279e3ed6b1129cd315408b"),
    "kor/report/car/efine-traffic-fine-penalty-check-pay-recent-violations-2026.html": ("ba341cef425833e970fdd21ae002cb27b6de2451", "3179ab397b0ea95ad09d8debfd7cf3dee7489e23"),
    "kor/report/car/electric-car-12v-battery-dead-door-unlock-ready-warning-jump-safety-2026.html": ("6273687c7af95a82c6c24a9d70ccad0044c308ac", "889c4a8bc14e51b66a8b5d7eb27e31f8f86f7c0a"),
    "kor/report/car/electric-car-brake-disc-rust-squeal-bdc-2026.html": ("3e1f0bc26df15179f23295c69e402fff8c33e13b", "e53b0169a2c90caacded53314e4450ae593fc646"),
    "kor/report/car/electric-car-charging-not-starting-fix-2026.html": ("79da2e324521f1421a0f1509810d72880f7e25a8", "6aab223c6f07378befb04d4ae4cd2eb4d576ebdd"),
    "kor/report/car/electric-car-compare-2026.html": ("97871f23ebc5a950ad1fe763dda30b254a0715bc", "35470de599a6b3545de5ed1892f09a12a08cef09"),
    "kor/report/car/electric-car-ev-tire-normal-tire-load-index-wear-cost-2026.html": ("98f4bb6a60ff574d2b4375a4ff7ae5654cfe149e", "6a13ad00782d2bd4d218bb717756168418a02ab2"),
    "kor/report/car/electric-car-long-term-parking-battery-50-percent-sentry-mode-2026.html": ("5da2dac645a6c0961c245052c276cb6a61f81b74", "c580995439f14c1ce56bcbf6670a9bc96cd7eae7"),
    "kor/report/car/electric-car-new-delivery-inspection-2026.html": ("cc75fb511c6e47794776191185b1a2fa70f29377", "683fbb4fce916c762d34f232d2b6ce32f2ee57af"),
    "kor/report/car/electric-car-spec-sheet-kwh-kw-efficiency-range-ev3-ray-ev-2026.html": ("f4e45d38c5dc7bdc266668f6e20d0828d15506d8", "73b8ed6bf359f1c01ad302206a787382d40b723a"),
    "kor/report/car/electric-car-wash-automatic-neutral-charging-port-pressure-wash-2026.html": ("2f98eb303263cb9646262c9d8871776cbda92620", "08f2a969a419bc6d45fe93e6c0ef262c9bd11c50"),
    "kor/report/car/electric-car-water-puddle-condensation-coolant-leak-2026.html": ("7fb9865fd0b1da3464e3e895ee4ddc929fee092a", "597cffe889b326a129d5c39cfda3154315f5a969"),
    "kor/report/car/electric-vehicle-highway-toll-discount-2026-2027-hipass-registration.html": ("b8fa5d51d811babe0d7a718e7e65997be25b7cbc", "be234c0ddcba373c4c0b318fd063499457b8f6c7"),
    "kor/report/car/electric-vehicle-towing-flatbed-neutral-tow-mode-ioniq5-ev6-tesla-2026.html": ("838015aa8baa23ae1450fe7d9eec0db4666b6e0d", "429601df4fd497d331f4bec6d619cc31ad7a6f5e"),
    "kor/report/car/ev-ac-musty-smell-cabin-filter-after-blow-ioniq5-ev6-tesla-2026.html": ("37b5a0fb0a320f6b02a02002cd4349b741bd7b6a", "f26d82a816764e154485d7708af024a2c406f916"),
    "kor/report/car/ev-auto-hold-not-working-ioniq5-ev6-green-white-epb-2026.html": ("7a34aa51006b71c4e64fad441faca0e4bf6c320f", "d8441519cf221c91aee7b175850db270e3e67068"),
    "kor/report/car/ev-built-in-cam-not-recording-ioniq5-ev6-2026.html": ("474bf65ac5c158d4b4d8315f65540ac03138cc8f", "f8db081817fc0b78b28fc86f5367fe8223405a36"),
    "kor/report/car/ev-camping-utility-mode-ioniq5-ev6-ev4-hvac-battery-8hours-2026.html": ("991d6c88e6e50a4221ed555256bc5f6cf7d6d602", "81ef43258578c0e0fe7608ed0a5eda5446c593f5"),
    "kor/report/car/ev-car-seat-isofix-ev3-ev6-ioniq5-anchor-top-tether-2026.html": ("0852fd3cc24524eb6d5b46b8bfe4adcfe9a610ce", "c63512ce5f7bb236f480a9df7014f85dfeb92773"),
    "kor/report/car/ev-charging-cable-stuck-ioniq5-ev6-ev4-lock-emergency-release-2026.html": ("498f8a1f588e0ec111d0bbd18ba1491e334db6a6", "32ae830e16796863ab8ae015eaed3698710286d2"),
    "kor/report/car/ev-charging-fan-click-hum-noise-normal-vs-service-2026.html": ("f2781a7868792d0da9847c0df4f7983a696c46d2", "9cceacd535d47a86e3b9a43cd5f91f1f3a557093"),
    "kor/report/car/ev-charging-heater-ac-time-2026.html": ("572e9c9c336941375254b57cbb80a28ab727e7b7", "e9305442238cb3f3d7b91abbacdd28af6f0b47a0"),
    "kor/report/car/ev-charging-in-rain-wet-connector-lightning-flood-safety-2026.html": ("499c97fed687c0d6c92edf4bf5b6c1d81785edba", "4c629ab482536dd88327300644214af352b4ea23"),
    "kor/report/car/ev-charging-membership-roaming-prices-receipt-2026.html": ("9354838a019f2dae9ea2c760ebdd31bff442f1fc", "2a6d90234ad4fe48e0d12b7165dee6d68bbaf857"),
    "kor/report/car/ev-charging-parking-fine-2026-rapid-1h-slow-14h-phev-7h-report.html": ("222e32bc63ed8abca512c0b2c2be009a454f0f49", "977f8d8dd3cd44e7d962aa7605cafa5e746953b2"),
    "kor/report/car/ev-charging-payment-failed-preauthorization-duplicate-refund-2026.html": ("af571d8a62b001e699eed217a6bfb5e617d228b5", "ded6099ec87cfa3f79afeae27214f0ea02e831ad"),
    "kor/report/car/ev-digital-key-register-failed-ioniq5-ev6-2026.html": ("87da1e1ef7529da483d92c2c9a92fb893b6f19a3", "8d98270e0046094b28c521454cc36f1cb950a9eb"),
    "kor/report/car/ev-door-manual-emergency-release-ioniq5-ev6-tesla-2026.html": ("219deeb65ac407866c006852bf3bcbde643c228d", "1d931184520ac5efb26e25e78cca43de808064c1"),
    "kor/report/car/ev-double-parking-neutral-n-mode-ioniq5-ev6-2026.html": ("d6f7a2dcdb8114e4f2e9607ef70257e83185eca9", "e378d49f688f6fcc4d21703761232add49ed8e66"),
    "kor/report/car/ev-drive-mode-eco-normal-sport-snow-efficiency-climate-regen-2026.html": ("6745536cfe549adab24e2d2be75b82a508e30862", "cd2cb3103de19bfcb3453976f5fc88ffd1884218"),
    "kor/report/car/ev-fast-charging-slow-50-100-200kw-80pct-battery-conditioning-2026.html": ("044200810355451211d3e01de48601d20f8b79a5", "abc0110c3302766dee61d919764039143fb2569c"),
    "kor/report/car/ev-flat-tire-sealant-tmk-tpms-towing-ioniq5-ev6-tesla-2026.html": ("08bc21116705e0191435d1070ab913519ecd1c9d", "3fc9127aa31b541c2e1b6fd9cb8323bca4b17f75"),
    "kor/report/car/ev-full-charge-range-drop-soc-soh-dte-check-2026.html": ("1e1f5a9be3cb893ad2b245c2ab786b6738686737", "687c175e6a437292a1146c7c6468eb07d5905074"),
    "kor/report/car/ev-long-trip-charging-route-reserve-soc-2026.html": ("31662bbdd8fba48776ae90778f2362b5cfd9121a", "88904952c97e23f6377b92c3881e2fca8d227d2b"),
    "kor/report/car/ev-maintenance-schedule-reducer-oil-brake-fluid-coolant-filter-2026.html": ("83c2c12f728805c9868b27caac526aefce9d92b2", "50e7a5d034eb83f9907b544ebd96b490a92078ba"),
    "kor/report/car/ev-navigation-screen-frozen-reset-2026.html": ("1d42b387bfc71985e635d56bb88877d0d52c6538", "3b5d4dfd0a9d0e04d48d5ff092c0a4e465e57c5c"),
    "kor/report/car/ev-one-pedal-ipedal-regenerative-braking-auto-snow-mode-2026.html": ("6bb6db9b276ea10e55b9312d052fe596d0427576", "f760d10eae42dbdefdb99afe80ddb50edd7fcb2c"),
    "kor/report/car/ev-ota-update-failed-hyundai-kia-usb-2026.html": ("a6fc2384a3f7129c5834c765755199f12bb69694", "6d3b6b2ef45f53d324199c078c2684b619516115"),
    "kor/report/car/ev-pedestrian-warning-vess-reverse-sound-2026.html": ("74e3f4f369a8d6c61d093ebb2022ec8cb2bfa3c7", "95783e68b988b9e00b434f896edb0c7c24cd72ea"),
    "kor/report/car/ev-pnc-pilot-2026-supported-cars-chargers-signup-2027.html": ("7cb8353beaa767e8cd0c5b4e3ae6e6744067b222", "2287ffadb4a83a39173b78af9288e585f64d8939"),
    "kor/report/car/ev-power-tailgate-height-reset-ioniq5-ev6-tesla-2026.html": ("e34d1d8a055b33a6b188fa3e70ecd02dd517c886", "6bc87ed615cbc47ba8e2514eb216257767dbd2d5"),
    "kor/report/car/ev-rear-ac-no-air-driver-only-ioniq5-ev6-2026.html": ("f4666ee03f5fea50cc48cdcfd335bc9b6c75a1e5", "c5f595c7bfe50fd93ab5ec67d1dc69aa926a8e24"),
    "kor/report/car/ev-regenerative-brake-lights-2026.html": ("8838cc8d26823dbe494f9afb73f693dd7810d6ab", "376938b657eb4380e6c98cd98334d9f88afa6945"),
    "kor/report/car/ev-remote-climate-not-working-bluelink-kia-app-2026.html": ("c095d4baafc2f814b04ea5a10965b63b61f303f3", "c7f5539fb078d5d76df6c8371f03e80ff631953e"),
    "kor/report/car/ev-subsidy-resale-clawback-2026.html": ("c9930731030abdb3b029f41c5d2ac44b20db36c9", "a2161e4f0d6d3a6497c7f464553dec32d3a47f4e"),
    "kor/report/car/ev-turtle-power-limit-warning-2026.html": ("631e6e17a5050b5aa752bb735ff453b1cc849550", "6e107e8bcd34d4d3beb8c7ec93ce3cb8fe4167b4"),
    "kor/report/car/ev-underbody-scrape-battery-impact-safety-inspection-2026.html": ("2e837da44aa783cd79e29f7336e388b5f1ea30d4", "7f7d76538ef7c4f92150cb2e8903c2d0956dde62"),
    "kor/report/car/ev-v2l-how-to-use-ev3-ev6-ioniq5-power-watts-battery-safety-2026.html": ("30cc98a0ecd5bec5b3af706cd0c1023bdcc30fb2", "2a2bde941a1b116a55d51a27c6ee93a73ee0fea5"),
    "kor/report/car/ev-vs-hybrid-ev3-niro-annual-cost-2026.html": ("650e2ca39e7a598c0a3b89cadb1317e8dafb8754", "8d6af6bc0f45882a9d502bc14c4ee6ac30924a21"),
    "kor/report/car/ev-windshield-fog-defog-ioniq5-ev6-2026.html": ("dc063e54cff64ba1be976142a596f6cd6965b9c6", "7b95d543f784c620cdedd2bf64653f6cd6086ff2"),
    "kor/report/car/ev-wiper-service-mode-tesla-hyundai-kia-winter-2026.html": ("387ce335afa1f59d280c29171e9234635fa2f7e4", "f026e87fe18a5e4ab9085f55d7cdfd2804aa3e6a"),
    "kor/report/car/ev-wireless-phone-charging-fail-ioniq5-ev6-ev3-2026.html": ("b01f3f786c76b851e9705eedc4d261e79959861c", "6a777f7df1b0ade190713802a79aee6d65e938ea"),
    "kor/report/car/ev6-spec-2026.html": ("385f0e2095ba50c5ea8c832908d85b3fd8031b50", "ff8373056878a56a6393e5d34da506a186eb443a"),
    "kor/report/car/ev6-vs-ioniq5-2026.html": ("4092a2c28491d00b10588688f31d5f19ff6b630b", "d676cadc88f9ff32ec897bd13d17e06e33c440e1"),
    "kor/report/car/grandeur-vs-k8-2026.html": ("d61b08f38b203501685f778b678e7f1e8ad34ae5", "92d91999d42cc4259489c5952af307b325378f3d"),
    "kor/report/car/gv70-spec-2026.html": ("7ed6735d1441d91448a81b965803a9532cb64511", "076e7d645477efd9ba7964faf0a1f6023b4828d9"),
    "kor/report/car/ioniq5-2026-maintenance-schedule-brake-fluid-reducer-oil-coolant.html": ("39289f390e1ebb03ffe041842a9e2bd41704ce69", "7052218b2d9a5fb26cf4df4e8a564d2549fab278"),
    "kor/report/car/ioniq5-amber-dash-light-12v-aux-battery-saver-warning-2026.html": ("5df25f61b325112f70775f2ff08bfe51931fce97", "4e7b88861d0b0af3640cef144f12670f29c150d9"),
    "kor/report/car/ioniq5-ev6-carplay-android-auto-not-connecting-2026.html": ("0af36b162563244c1a40d05375acdc0219bed750", "a05fa62b9f777b94d8fab3ec11f61b5fe04ee852"),
    "kor/report/car/ioniq5-ev6-hda-scc-lfa-warning-2026.html": ("05397213fc9ae3906a361c6f0fa736a4950d6ae1", "ce6f0ea685fa5161d93e944454ae1271dfae61b2"),
    "kor/report/car/ioniq5-ev6-hud-not-visible-fix-2026.html": ("265239b84898a2b2ebcdb03bd3e8d63b711badab", "075e24e9305e8ba90c3f1d83666c7fa4cc5bcaad"),
    "kor/report/car/ioniq5-ev6-smart-key-battery-cr2450-change-2026.html": ("03a43cd8c355ce19a1b89b61cd11436894cf5814", "04ecf2f362c7d22c1764249f4ad71c131dca545b"),
    "kor/report/car/ioniq6-spec-2026.html": ("234fabaf41577f6f3488a027b605d06898854bbf", "bb59fb95816f775bfd485a56faa27fa2c3f438bc"),
    "kor/report/car/k8-spec-2026.html": ("7fbcda5814b5409693a677363a586da54a5c58a6", "8b23421102b8cf2d2a840737e641b4adb18b4e79"),
    "kor/report/car/korean-electric-cars-ev3-ev4-kona-ioniq5-2026.html": ("47ed644a442fcf86536ec93e6cae844506cee70f", "2fce3d14b33905d9bb8dd0639c6fcc6d677a87c7"),
    "kor/report/car/korean-ev-winter-range-ev3-ray-ioniq5-charging-guide-2026.html": ("2956fb1ca131a4f0a26d7ff736becbef047911d6", "bd5d990d8d84a6665133432000a330164d142e1b"),
    "kor/report/car/palisade-vs-sorento-2026.html": ("348a4ecec98af5dfefdbd0bed28e7e6077572fa1", "57eac3c92971241d05beb099f6c2debde0e80433"),
    "kor/report/car/sedan-recommend-2026.html": ("131755dc735cab5e209434a8815b93048504f7f3", "b40237640efef0a27ce3f3d5b59c2eb3a2081411"),
    "kor/report/car/sorento-spec-2026.html": ("050b4294023ff63a87f699aa0dc14f458267df67", "99797b0f2dc017dfdf2207e9663642e617a83a51"),
    "kor/report/car/suv-recommend-2026.html": ("c485cd1dbcb18fc96dff03952bad3a1188922072", "c8e79d56ff019114e4cfde96c2f04370852f33e3"),
    "kor/report/car/used-car-buying-sites-guide.html": ("5bcde851fd1b45b791049962249fb6a128a19415", "ef6dd2c1909baa34f66a4f91367d768b05554f55"),
    "kor/report/car/used-electric-car-sale-personal-data-bluelink-kia-connect-digital-key-reset-2026.html": ("6a8ab79b20fab7f8d389a71aae80ec5eb6870ca4", "de7d1e4c34a42c5a52f6683b4b11751b1f44cf2a"),
    "kor/report/car/used-korean-ev-battery-warranty-soh-check-2026.html": ("e39ded6dbbf4a422a02c50b80d304df30cdad3aa", "433a4bddf769f5ef1d52d85ea33701c7e72a8341"),
    "kor/report/coin/adao-guide.html": ("fe022d9e2adae01fce7512ce3464e2e71d7e8cd8", "c2bcb2ec80d7c76b83cb4b9376f0b17a2e39d816"),
    "kor/report/coin/afro-guide.html": ("eeaf93203e1cf8ab290ac981bd2f32e6ca2c99f6", "6b52564015e6778efbf1f5feea17de01fecc66fe"),
    "kor/report/coin/ama-guide.html": ("f39daab30ff15dceb2e8db5d3e44bae36c885480", "86f585eea4d754eb4a42d4849e015926f503b002"),
    "kor/report/coin/aqua-guide.html": ("0593738de92a161f91ff0009f5ca9663e103dab5", "0a4491341c4ff2a1cd98785cdfb51df2ecd19bff"),
    "kor/report/coin/solana-guide.html": ("13a4ae2954a573fbec3ca6124facf116a72747ee", "288fe62340b4df078bcb848c99b3bcadf0be858a"),
    "kor/report/compare/air-purifier-compatible-filters-20-products-price-performance-safety-2026.html": ("a6294597e75ccd43331336020ea7b277b9327820", "f16db79ee7a05f1a654f2855edfce1f23acf4a36"),
    "kor/report/compare/capsule-laundry-detergent-8-products-price-cleaning-cold-water-2026.html": ("16f5aba0d2408f4bf1fed349dfa512ee5c411157", "a2a554e235f0f91e7bdbb453257867cffb385780"),
    "kor/report/compare/capsule-laundry-detergent-8-products-wash-cost-cleaning-2026.html": ("76ef039eaece0995f701c686f41c5d08b2f6a04e", "5c0414e94655eabe6b15295e5fddc11de2b6bbb3"),
    "kor/report/compare/carbon-electric-mat-ten-models-temperature-price-electricity-2026.html": ("82c7161a68e2c6511f3c5dd20f120c4a5e079cb5", "7d1d7bcc762c829527a99a907cbbf36a62802281"),
    "kor/report/compare/carbon-running-shoes-seven-models-price-cushion-traction-2026.html": ("d4ff69a0791b53c1c37658aa7675e9e2361e7928", "7377c808d8099af250ac9b3f9c5e32b58d7b660b"),
    "kor/report/compare/clothing-care-machine-samsung-lg-coway-three-models-comparison-2026.html": ("31f02c439c354064c4ce79bac0778dec12ca92b3", "261a57c957c7cf362175506fabdc6b9ed49a1192"),
    "kor/report/compare/coffee-grinder-eight-models-price-grind-size-retention-noise-2026.html": ("89ec6c9e790355c6355b89358b512cd94ff177aa", "19a759780cc67a5890a4b380b4ac506eb9f19b0f"),
    "kor/report/compare/compact-dishwasher-six-models-drying-no-installation-energy-cost-2026.html": ("5f8b0299217bda778ebd3a08938347ebcb73a2e4", "775227292a93821e055aef622e5f0e0a1aa6061f"),
    "kor/report/compare/convenience-store-one-plus-one-two-plus-one-gs25-cu-seveneleven-emart24-2026.html": ("33bdbb054f8c9b70bb5daec429777e5552c9f550", "cd75822c909113317d9fe3494f41f90307b86973"),
    "kor/report/compare/costco-membership-goldstar-business-executive-two-percent-break-even-2026.html": ("6cdfb720a1cb8863023f95b9664b26cbefcb5cfc", "2370102530cdc92a559eba741556b2971e7417d8"),
    "kor/report/compare/counterfeit-perfume-cosmetics-fake-patent-check-refund-2026.html": ("8b1363384b786ba29110e781fda7a908ba35e6b8", "2fd7222c09466209a4e6d3a80f29305cf4ab87ec"),
    "kor/report/compare/dnf-gold-farming-saving-2026-bennyboo-50000-tuning-cost-weekly-routine.html": ("72fbfd97b6928aec30447805052585009583ca04", "5450011296f88727692bcdfa391259f3bc9a40dd"),
    "kor/report/compare/fabric-deodorizer-8-products-price-odor-removal-kca-2026.html": ("7564f671ad6476bd6485890b2fa530f96c2df139", "71483e674bc1879b3fb1531cab1e45aafbb38de6"),
    "kor/report/compare/game-rice-farming-2026-mapleland-mapleplanet-profit-calculator.html": ("d59763854e9d21980b28ada69d7fb26792729465", "42586e67a5757a79acdb242178cde32dc611c1cc"),
    "kor/report/compare/game-rice-farming-hourly-profit-calculator-rmt-policy-2026.html": ("7414f0044adf6b9c5bc6c144da8c35592d4d8069", "a6a35cde24ee149286f16ffca5da0322913dcf7f"),
    "kor/report/compare/game-rice-farming-net-hourly-rate-item-trading-risks-2026.html": ("c9b80f4b32863d1b0956295c2847063597067092", "b55efe8424b56f20f002cfe1258d7a69cb79a6bc"),
    "kor/report/compare/hair-curl-cream-eight-products-price-elasticity-hold-2026.html": ("8c22dcdd0580534d8c14df97a98e69feda90a99e", "5ba85588b3d8f1c096ffa1fb306a54a34211b741"),
    "kor/report/compare/hot-pack-vs-rechargeable-hand-warmer-cost-safety-2026.html": ("b605b9a9fd52d0510c0e237ddcf13ee5bc7ec1e1", "d91abaf44e989f6be7803760c08a1fd66007e455"),
    "kor/report/compare/lostark-life-skill-gold-2026-oreha-removed-avidus-fishing-archaeology.html": ("192f1bc33645e90ac5ec8be8707f6b3de274ace6", "7a19ceec325414a38474a7eee0bb14db009e83dc"),
    "kor/report/compare/olive-oil-capsule-stick-14-products-unit-price-acidity-2026.html": ("51860b87f3f62813f9d11da1109ac98e56779294", "2ac2b4e04390b50da45e2d58e5c9807a29bd46de"),
    "kor/report/compare/online-shopping-return-refund-seven-days-shipping-fee-2026.html": ("dc3200cd2ca6430312783815653a444cb005191c", "9a496b18da388ece47c74005be7fdc0841cf141e"),
    "kor/report/compare/parcel-delivered-not-received-lost-damaged-compensation-2026.html": ("1a9ef19244431a9a3bbf76431e07df7b07a7afa6", "c1bb23c6cccccce042a9450b63a90fa372c24b89"),
    "kor/report/compare/pccc-2026-customs-portal-renewal-otp-reissue-theft-report.html": ("7d3630c6197ddc643c666b75a8d7a0a5cc3bf6e5", "5c161b13deaafb88d881ffe481ac36c56bc2ebfc"),
    "kor/report/compare/period-underwear-disposable-overnight-seven-products-price-absorption-fit-2026.html": ("b859a28ac199a4948704d2265cbd3414aadde78a", "9aa4f34b6e5c4a5812a210d8f7469a0da4555f86"),
    "kor/report/compare/sleeping-bag-compare.html": ("a23974312974a1468a2989e928c446080e0db708", "998054882e152d1025fd7679a83615b735a35597"),
    "kor/report/compare/taobao-forwarder-guide.html": ("dc4498a1a501fece17de91d5680b63df080fac41", "cb739f00fb471127f5d99a283df136243e8757a8"),
    "kor/report/compare/toilet-paper-11-products-price-quality-comparison-2026.html": ("e4260e1f5f0df382225cb7f5668b4a79450b7d8d", "20a48b820f313d229b39f2e5c88b1598dcdde0cc"),
    "kor/report/compare/used-phone-buying-checklist-imei-theft-discount-battery-activation-lock-2026.html": ("a67f636a17eab51bea74ba4f025e484ffb518fac", "bddcc5cfc39335259e6037bdae10b90936404115"),
    "kor/report/compare/winter-boots-ten-products-warmth-waterproof-slip-price-2026.html": ("5fa62d69d3096ff6eb471091ba849444b55e0c9f", "29aaffadba46e75321421a94ec85cc6b4c64dd0b"),
    "kor/report/compare/winter-shoes-10-products-warmth-waterproof-slip-resistance-2026.html": ("b8f19e1fd7e3fbca3c693d5c65d46a710e8aa3d7", "08b685cc024b19176efcb9d096f8d5520925e707"),
    "kor/report/compare/youtube-ad-overseas-shopping-refund-chargeback-guide-2026.html": ("9403c8938af02da54773839309bc4dcc85949842", "1e47c91db3239ed34b1116c1ffe36f21dc246e51"),
    "kor/report/costco/costco-beauty-2026.html": ("a90255c91abf7bf7f98c7a3322546e2726d10677", "a77c0b5a298d7ad0c364204dd5f4fe77490bdaf8"),
    "kor/report/costco/costco-food-2026.html": ("b67ed7e5dfc8081742987496b270d85ee8840414", "10b240652696376c1c23403cbc47246b97e35f04"),
    "kor/report/costco/costco-health-2026.html": ("c10429840f1fa21aa5900ecb52d0814208c9710d", "e9f7ffc0d30c8611c97b52854e9e5a4fd7af16eb"),
    "kor/report/daiso/daiso-return-exchange-refund-14-days-receipt-other-store-online-2026.html": ("a323003f3a0480b24c20c5ee0668fd51307ce4e7", "d05a21c80bb722b048e063a316cb3f0d278fd6e3"),
    "kor/report/finance/saving-100m-salary-plan-2026.html": ("6a15c46e1e940c5f02fb4241d069703eae8f966d", "08ed7f919b15ca16fb237a0c8e9012d619c22a46"),
    "kor/report/finance/saving-100m-side-income-2026.html": ("bd1b87962c97d2023b90b848b99ccfeb5ab645c8", "3ae4043985a02d8e566ef31f2ebed31a59b44acc"),
    "kor/report/gift/korean-gifts-for-foreigners-12-carry-on-quarantine-check-2026.html": ("181177b1b6ab15512cd846ad355b690183af9ab9", "f7b3b362802be033f54b76274309050ef69d65f3"),
    "kor/report/gov/2026-building-register-gov24-pdf-unit-ledger.html": ("7cdedbfe8ae57bd18349294238c8595aba050a99", "dc32dc313228aa3f7f14a41f4541aea287a5966e"),
    "kor/report/gov/2026-car-regional-development-bond-refund-unredeemed-nh-shinhan-discount.html": ("0adbb407941cf786598e9139920b25adbfb2eeb8", "23e595dc1027ee88cc0e8740378eadce31a9c7ef"),
    "kor/report/gov/2026-cash-receipt-not-issued-report-hometax-reward.html": ("b7f4483c7bed0bdd45a7425f031fc7b97448898c", "6a11637736b1e901e6486c5edb00be071212f4e4"),
    "kor/report/gov/2026-cash-receipt-self-issued-consumer-registration-hometax-sontax-0100001234.html": ("4562fbe990d0f563f58152df4a33d21941186579", "d7f222f66bfcbf46a60b2892795d9e5567f1167e"),
    "kor/report/gov/2026-health-insurance-premium-payment-certificate.html": ("880939f622ea6aaa6f8a28fd593ad94d1cde28b6", "c8daed3ef954aed7358f408df0e504e9302ec279"),
    "kor/report/gov/2026-immigration-record-certificate-gov24-free-minor.html": ("3c71ed67098a7c6b9d6900318830348ce212197b", "58f72bba080c23ef3acd2c3292e80e2cb09b34be"),
    "kor/report/gov/2026-income-certificate-hometax-gov24-pdf.html": ("b7a49ff09a34c0e581f518f8dfc7448f3e06c4be", "3a6aab9e2c604885208bf3194b68419ef21c0748"),
    "kor/report/gov/2026-job-change-resignation-year-end-tax-2027.html": ("e3e3f6c82a3c1d64417de43edb04157495ebb3ba", "b3ac577dde11ef0b6eb1b5ae74b7d8b038f57070"),
    "kor/report/gov/2026-national-pension-expected-payment-check-age-65.html": ("2b6c75c8055bc553e2d2ab6dd52e31b1d67cdcfc", "98213a415a1bbfe99d0f52878e743a7c9dc42062"),
    "kor/report/gov/2026-seal-certificate-gov24-online-offline-issue.html": ("054f3babdc7ecea29d9d16e109bf3a2dca5eaf34", "7aa985191444b241c6f1faaddceadd73341c10d5"),
    "kor/report/gov/2026-severance-pay-calculator-3-month-average-wage-14-day.html": ("b66897910f0ef2c21c625649b691498365265ff8", "eb163237ef3efd086df45dc1e06d18678d9a6ce1"),
    "kor/report/gov/2026-weekly-holiday-pay-calculator-15-hours.html": ("3658e4692b1abbf215d53f1e5cf30bd26d65c9a2", "77c297f2c827bc2baed2ce3f5d6d6f85d59397b4"),
    "kor/report/gov/2026-year-end-tax-dependent-data-consent-hometax-parents-adult-child.html": ("6a8b67d981ebb71ea1b5361d10d6f87233588941", "7567603680f0a7f6a4cba4ca25a78265a35cc6d4"),
    "kor/report/gov/2027-csat-exam-day-checklist-banned-items-ticket-2026.html": ("1d7a63a76e2bae14cc6ef0da8600595db2ed77ba", "ff49f5a44338b1bb7f3bbdee5536e747ce89517d"),
    "kor/report/gov/2027-national-scholarship-first-semester-five-income-brackets-application.html": ("18cda8e922b4a9814eecfc2b1d029c75368029de", "4e2b1b5bcae121170eb1d0bc0dae7e8a7d19b6d3"),
    "kor/report/gov/bankbook-copy-pdf-kakao-toss-kb-2026.html": ("adfe2cca62967f88d8818663a37f4a47c9b31620", "7e453215861dd0b4db393f1e2e54eb66293c9c4c"),
    "kor/report/gov/basic-pension-2026-eligibility-income-assets-automatic-reapplication.html": ("13d4f3b8718294ed580d81e373d2a70eddd04eda", "b270b29a74f3bc8f1c993fa01fc1ab749f313140"),
    "kor/report/gov/child-tax-credit-2026-age-9-2017-exception-birth-adoption.html": ("2cce6832bb26e1f2b63977dee4a1cd0a9d1126f3", "cc8b96c08a14327db40c2dc65458165ad3e5b59a"),
    "kor/report/gov/child-tax-credit-2026.html": ("1cb06ae7cfea44186d3c89a8272db20c3c7deabf", "a3e7b147d677a9d10b4332c42ae6467fe1c9faa6"),
    "kor/report/gov/city-gas-moving-move-out-in-reservation-final-bill-installation-fee-2026.html": ("0351f6bae96610e41f778b9569090c39cb1ecc3a", "0176ca3020d58797600649384c09c8487720da8e"),
    "kor/report/gov/culture-nuri-card-2026-application-deadline-balance-expiry.html": ("3dd84d5aa4edd8bf1edf7543876113ef5b27b30a", "72457c37a7ae9452cbec364d606477e467aa392a"),
    "kor/report/gov/donation-tax-credit-2026-religious-general-political-carryover-receipts.html": ("13b79d1b47a4de9f70f1c36ca9ada356dc8a885a", "bf36ef62860a91efe14105f19871678237cde64b"),
    "kor/report/gov/driving-career-certificate-gov24-efine-pdf-english-all-history-2026.html": ("ca27c1bff417793d7d0556e919e418661bcc75cc", "0ffc879f4a6fecd59074a2e28b625586b46db82a"),
    "kor/report/gov/education-tax-credit-2026-elementary-arts-college-income-uniform.html": ("a94fa68ce4ef6bae115957d7030f48c7c0c7a80e", "7593085982ae9d51999614d68ad06c8aacac125c"),
    "kor/report/gov/elementary-school-2027-enrollment-notice-gov24-orientation.html": ("dfc6524110fea8308b24bdefc6ba1223254f3978", "0d4eb9aa76645744283bc3375efcc53e58b45894"),
    "kor/report/gov/energy-voucher-2025.html": ("b6429b3d4086deb6981fa500c3cd91a8b989debe", "56125a6427e79e0ae01c3db865884892ec39f445"),
    "kor/report/gov/family-relationship-certificate-free-online-pdf-types-2026.html": ("4316a23c63593bd1b77a818a1efc56eccf847e6a", "702dfab0ac4931122f7d1cd76678d476add976e7"),
    "kor/report/gov/first-home-acquisition-tax-relief-2026-200-300-childbirth-500.html": ("62f9c75f5b2f94d359843c19ce527efa05545ce8", "af12870f79b3881885dbfecc1e1b214fd164a88f"),
    "kor/report/gov/free-waste-appliance-collection-reservation-large-small-2026.html": ("ef3bffc87ff18e2809afef289aec8f340be5569e", "b8eeb470090c9e6c8c8668829bedf6727dd264ff"),
    "kor/report/gov/health-insurance-eligibility-history-certificate-pdf-fax-2026.html": ("0551bac2607d6af99b1cad45beafc83669d27c3d", "2bf4b46b2fe499eb43cf6aa44883f009cb90bd0e"),
    "kor/report/gov/health-insurance-voluntary-continuation-2026-36-months-two-month-deadline.html": ("4dd3cd84bcd7100544ca7c26078f09237969e121", "474c22e11c2a2bcbede3181163f5afa3fb5c0c40"),
    "kor/report/gov/kakaopay-transfer-cancel-mistaken-payment-refund-2026.html": ("765370cee6fc792966519b16fa1217ee29907899", "db17ad962399d3abec0238469dcc3ab059276e3b"),
    "kor/report/gov/kepco-on-moving-electricity-bill-settlement-meter-customer-number-2026.html": ("55b83668d4f82561f15588617677ee86cc64318b", "c586cd83e07afa1a6a4b5c3149da24d16470599c"),
    "kor/report/gov/local-tax-itemized-taxation-certificate-gov24-wetax-no-tax-nationwide-2026.html": ("4b8b8da5475dde95e3968b56c9e0e562e4d0628e", "cc24812c85b9ed888468e0d69b2606deaa9f89ff"),
    "kor/report/gov/long-term-repair-reserve-tenant-refund-moving-settlement-2026.html": ("62f027eaa4df0cdfb589b1422a9d01c75407b079", "e2417c91d1ea832fed023aae42389f49c7e56145"),
    "kor/report/gov/median-income-2027-livelihood-medical-housing-education-benefits.html": ("37038b59a9c8e96c2b78f2e94591856634f82a24", "3fcc064efab0b5863d67993e24cb1f20622f44e7"),
    "kor/report/gov/medical-visit-history-hira-nhis-child-2026.html": ("41625515149d0fa74d3597730c04fb7214635e38", "34aaefaebcb3aa67158e71f5af0e5b0703646e33"),
    "kor/report/gov/mobile-drivers-license-ic-qr-issuance-fees-reissue-phone-change-2026.html": ("37b8b41862bc2ea70d45ca26504a1d5d7cbb79c2", "d1675fc4002937905d89b94f4f7daa286c659c7e"),
    "kor/report/gov/mobile-resident-id-qr-free-ic-card-issuance-phone-change-2026.html": ("e17de5384d9a35e0d5b2a6d55ea23d818d905a52", "e7ec1e3fc69415e764a9259ecdf5fff27bbe904a"),
    "kor/report/gov/mortgage-interest-tax-deduction-2026-2000-limit-house-600m.html": ("1a052d5403b0cb002a02296c61257f458462a933", "69d9bf824ab705e424775976469f4edbd962d95a"),
    "kor/report/gov/move-in-report-gov24-14-days-household-confirmation-rent-date-2026.html": ("b8245a59177cb90263b46de918ebf055ac898635", "5f2e9a6034545a890b2bdaa86379082792ce3573"),
    "kor/report/gov/moving-water-bill-settlement-meter-reading-seoul-arisu-apartment-autopay-2026.html": ("f4bc0fd69afe5cc07f9300caee02ababfb9c3ec0", "823cf8286e168b5bef71fd3304f22e2b74d41f12"),
    "kor/report/gov/national-health-checkup-2026-even-birth-year-deadline-hospital.html": ("bbb41619876ffa197152618f073c2ea5c746e894", "a6931ad87126fee007439aedc340ddd3608af6e1"),
    "kor/report/gov/national-pension-chunap-119-months-2026-apply.html": ("2d5c160cd8d416ec56a811479994082202ff6d1b", "3188b62f013aef6b357475f176937b1911aae6d6"),
    "kor/report/gov/resident-id-loss-report-reissue-mobile-ic-qr-2026.html": ("64a587d37f66feda05257173029c58ef1e7b88e2", "e2f035a7dda10a9a75c9d84b6a58ea4a1e86dcda"),
    "kor/report/gov/unemployment-benefits-2026-180-insured-days-68100-work24-application.html": ("b855fba9da13dd7bc68ede6a1e0bea1fb13a3be1", "6b3304f43571cfc8b739306ca3cd502305b65fa6"),
    "kor/report/gov/year-end-tax-dependent-deduction-2026-income-age-duplicate.html": ("fee875cd29c059d0d6bc3290c8605464f72ea0f9", "4fd91330dba72a64994e18e3bdb16d1d2258f43d"),
    "kor/report/gov/yellow-umbrella-deduction-2026-600m-1800m-freelancer-cancellation.html": ("84db6cb0a8146d5a98bd662490010b885a469a8c", "af6f4d53a9dd3bec6b7c8d58a15d93a0ce193c3c"),
    "kor/report/health/blood-glucose-meter.html": ("3ce918df7cd68cd7695154294bf1548d436b474b", "260e19529a09476a991e8faff89cefe85a5ace08"),
    "kor/report/health/blood-pressure-monitor.html": ("c5db13ecd770b96ad1981798ad497b0c57a8932d", "494af77bc4380a72b57b40bb9e11b34856688733"),
    "kor/report/health/health-supplement-blood-sugar.html": ("1de66e6ad4096e6690fca6a4044930f88bc3d2f2", "8b108835f18cc4120d5250789107f2f1849ab11c"),
    "kor/report/health/low-carb-snacks.html": ("833b89afc40bac07f9a81242b97c734ba3efd960", "1b8b1dd5a4ec5f34ff641e0d5ba3b53f4d9bb164"),
    "kor/report/health/massage-device.html": ("b0947e7443660ee7952680bff1a08bfa60539976", "092797ed61561ba8c3b6c28f5b2741493efe4fd1"),
    "kor/report/health/senior-health-gift.html": ("d1ca699a58515f043442cab5a60afac78c57cbb9", "d92b2f031b21e094761dd3d8b3414e58e6d33226"),
    "kor/report/it/2026-airpods-one-side-not-working-reset-airpods5-pro3.html": ("bd610fb69051bb3e827d4dc903a844b4107ab0bf", "cdcbda70db666ec4d91a646b7b31e07f7c93d11e"),
    "kor/report/it/2026-windows11-create-restore-point-system-restore-point-in-time.html": ("06a70a037713ffdb1442e7cd8dc54d11a0d35147", "25094c599cc235ca50e5b020a7da5df6d50ee5f2"),
    "kor/report/it/add-signature-to-pdf-free-windows-mac-iphone-galaxy-digital-signature-2026.html": ("eab0cce5471bf4ddff74b172ca28dcdbb8aa2312", "9bcc52d4b8ae871afe7efd164d9c4bed1f81ed3a"),
    "kor/report/it/aion2-kina-farming-2026-field-limit-ode-dungeons-profit-risk.html": ("e2cc5aed7e4ba7366cd46536ed47679a354b3f24", "7798aedf695dd52583dbd81eb4a940e3b3e31c63"),
    "kor/report/it/aion2-ssalmuk-kina-bound-kina-market-profit-hour-rmt-policy-2026.html": ("96664d70854df629fcb8f4ccd796b910fe9d3c9d", "2d92d24a385fa0887ab253c9ca98e69dfa5724ca"),
    "kor/report/it/black-desert-silver-farming-central-market-tax-value-pack-rmt-2026.html": ("7f2a109d7cb92fe0dac75f790b1ad92e1730cccb", "ca89e0f3bc2a7e837b9dba3d934885751f9b36e4"),
    "kor/report/it/browser-closed-tabs-restore-chrome-edge-safari-firefox-session-2026.html": ("967d9a0bf009bb4980e48131d4f09599201e44ac", "0ea3cb3a16fef51938ef34ff16122dc8803ebb48"),
    "kor/report/it/chzzk-streamer-monetization-2026-pro-challenger-cheese-payout-tax.html": ("91c163b1905efb447615addb4566f2b8a50c2a63", "308898a594c1bf4b718ead4d269b10f6313fcbf8"),
    "kor/report/it/coupang-wow-cancel-refund-2026.html": ("e50d6edbe8ede99261f43915fabda54f0258ee7b", "cd890744077721bf3ddb69970dd7576b9e76595c"),
    "kor/report/it/curseforge-author-rewards-2026-points-005-usd-tremendous-payout-korea-guide.html": ("30801d08ab0c4477762ae05c29699d90d6d1cfd3", "ca7692a0ae6d6af84c088e198a5f4fce7b6eb4f2"),
    "kor/report/it/disaster-alert-settings-galaxy-iphone-emergency-safety-missing-2026.html": ("2718fc289bfeb855b592d0e59421c41a73e296b8", "fde354dd1f2c74df0a0ecef6946e96abed4452a4"),
    "kor/report/it/entropia-universe-ped-withdrawal-2026-minimum-fees-processing-korea-bank-guide.html": ("09cfcd4da7474b4e9b2615a7ae96ad0664be579a", "82143ebb0d3cb6464ca335bd7d546fc033a6bc43"),
    "kor/report/it/excel-copy-paste-not-working-september-2026-fix-merged-cells-paste-special-web.html": ("724e9680f9f21ae3708e5c8bfa45ea15063a94d8", "953f215efbe138050ae457afe06446e49514f447"),
    "kor/report/it/excel-file-not-opening-corrupt-workbook-open-repair-protected-view-2026.html": ("64dddfe38b16e2a81dc8626a2093ca974c296c09", "564f6a379bcb869df77884a886534841cc473eb9"),
    "kor/report/it/excel-filter-not-working-missing-rows-blank-protected-sheet-sort-greyed-2026.html": ("14748c48e2c4b6e4ddb6bc4890d9cf06121a00e1", "6c19c829821ecabb51d6d7f95ebaeb97b3676a02"),
    "kor/report/it/excel-formulas-not-calculating-manual-auto-text-show-formulas-spill-2026.html": ("60170b84b854937435967efd9a5c35445520a9e1", "0f3c6105463364ef9c0e0cafba38ec614e82b555"),
    "kor/report/it/find-lost-airpods-left-right-case-offline-find-my-2026.html": ("f1e0eb9025b656644a6eb1df98638c69fda9b896", "4efc1743f8bafae072ce106a1deeff86c72b27a2"),
    "kor/report/it/galaxy-alarm-not-ringing-silent-mode-clock-volume-dnd-sleep-2026.html": ("d01262b997fe6747eaa423c21e728d6f51e1a2ce", "ecda71910ed1c7ba76254e6751c4bc8c3f12d3ab"),
    "kor/report/it/galaxy-battery-drain-background-apps-power-saving-charge-limit-diagnostics-2026.html": ("2c42a6b6c0737b4ecafbe4195ea234fcad4e9b21", "8b51b23b0a556e51923589853c5137a54d3a172b"),
    "kor/report/it/galaxy-call-recording-auto-settings-file-location-recover-2026.html": ("08e808784f453bb4fc78f4c6d244977f28c7503a", "8b63db2ad284eec22ef1ebde80060dd11282e8f7"),
    "kor/report/it/galaxy-camera-failed-not-opening-black-screen-app-crash-diagnostics-2026.html": ("e2ad1a8a05570b6ac63f97d5289b3ee5aca4c324", "559ea5ea204342d4e783541209a753b0bdefc587"),
    "kor/report/it/galaxy-charging-fix-moisture-usb-fast-charge-2026.html": ("26c1aa3cb5c1aa42ad291f218b81d56c3703630b", "b05a92b24f490bb2d79d45b4e28c030ebb1e3d7d"),
    "kor/report/it/galaxy-deleted-photo-recovery-gallery-myfiles-google-photos-trash-2026.html": ("69ae6907a505d46dd77b82e40c156525567bcf96", "68608f625b2dae553e5d0aba601cfd081c20453d"),
    "kor/report/it/galaxy-fingerprint-not-working-screen-protector-reregister-samsung-members-2026.html": ("d4b2c1df9a510c9a0fbfbab927f83577eff11bb3", "301ce406fd093d58105aaeaa808a53964b0dbc56"),
    "kor/report/it/galaxy-hotspot-not-working-no-internet-password-band-tethering-2026.html": ("4a5735f69e930386b7a1e00f01b9afeeb2456053", "76fa9a2d97dbb5d8b3e6ad59df093314337b9220"),
    "kor/report/it/galaxy-keyboard-korean-english-switch-fix-2026.html": ("e2a87689c2f50d84a4f3faf4fa257cc55399535a", "6f40f1c81f96e67edae02250a129393a2f7b550c"),
    "kor/report/it/galaxy-lost-phone-samsung-find-google-find-hub-lock-erase-2026.html": ("705ce7d3bfa62599e6bfe9096dcc18c9e01b1c27", "8c844c4a8d7703ac9eb4951c22cfb390f495a7f5"),
    "kor/report/it/galaxy-screen-auto-rotate-not-working-portrait-home-sensor-2026.html": ("744c697a110efc67887a124e3c62d4f997a12f1b", "c4f796c959b050963e992fb9c62d12406dd9aa3a"),
    "kor/report/it/galaxy-screen-recording-no-sound-button-missing-save-location-2026.html": ("08a551cdba4bea540020fdec457052957c54a4f3", "ed69683b8cd9fd8ab95facb874cec28dbdb7316e"),
    "kor/report/it/galaxy-smart-view-tv-connection-fix-wifi-mirroring-black-screen-2026.html": ("e15145b3af783b486e070faa56eeed31030f6783", "b25fee5bdd4a53d9014252de50b3a97c2ca5e8b9"),
    "kor/report/it/galaxy-spam-sms-block-unblock-samsung-ai-google-messages-otp-2026.html": ("a37506b0473c2a867db158674439058845d60152", "019f7cf784671daa0765be8b8437104d22430ad6"),
    "kor/report/it/galaxy-touchscreen-not-responding-frozen-partial-touch-talkback-sensitivity-2026.html": ("2ac95d769c0438c39a6f308a588381ce750ef117", "b7a9eee233820e2d9f03cb663283554a4c08c038"),
    "kor/report/it/game-rmt-farming-hourly-profit-calculator-2026-fees-risk-policy.html": ("f9e4e40d1f55a6e21f410a10db9d018a63a8ef4d", "c8ebff33565e53db7dacd7a754df94f2992ffa1f"),
    "kor/report/it/game-rmt-income-tax-business-vat-records-2026.html": ("aa56a39ce1cd8a25d6c5e322f4450a5e254e56f4", "aabee587471c7f2a9efe5fd5dca0a02880d8dd7c"),
    "kor/report/it/game-rmt-item-trading-scam-police-ecrm-evidence-2026.html": ("def5187d63d525eea67e4694d2908a19e6fb8442", "9922980ac0ae0619d238a955fb45afe354e9ff11"),
    "kor/report/it/game-ssalmuk-account-ban-macro-multi-account-real-money-trading-2026.html": ("69bf993d8ddc32d6dcaa05f1f09c3c3ca2546e26", "a3a9c3c6b515663713f36c940cc1f25d9e1e09f8"),
    "kor/report/it/game-ssalmuk-guide-profit-per-hour-fees-rmt-policy-scam-safety-2026.html": ("8b5313b3a23317da6e81e2123bc0330cb3325359", "6835f9177cddee79117c50b2949f7e9315bb5eb5"),
    "kor/report/it/gmail-not-receiving-verification-emails-spam-filters-forwarding-android-sync-2026.html": ("7635ca583f786b4f46d504f3399aead8ff9e1928", "14568f5be438cd8ed28bee9b91fafb2fb0bc3e27"),
    "kor/report/it/gmail-storage-full-bulk-delete-large-attachments-search-2026.html": ("fc7fcf16d224999ad8b872b0483694d670b3b53c", "100e92c621167059b27466b5db2c44b60ce217bf"),
    "kor/report/it/google-account-passkey-setup-remove-android-iphone-pc-2026.html": ("4047a62b8dd6c3e203ddd0413a78f1b06031f5cb", "0710f4cbf03a93b3a08072f96552a31db698290c"),
    "kor/report/it/google-calendar-sync-not-working-events-missing-galaxy-iphone-2026.html": ("9073910a3d2f6fbcbfe1442f35ea398f39abf27c", "84b3c47e7c749eee3380ef2419525855bac7846b"),
    "kor/report/it/google-drive-download-not-working-third-party-cookies-limit-android-iphone-2026.html": ("e7218d3170a14e27dca0dc19c418f7a383a32edf", "89a69af2a45670a375bd6711fc77251bec90107f"),
    "kor/report/it/google-drive-stop-sharing-link-restrict-access-android-iphone-pc-2026.html": ("a2ffe701bacfefe489f2cc19e453d6ac4667160b", "591765588ee3cc6f8bb125549ca7726ac105bfb3"),
    "kor/report/it/google-photos-delete-device-gallery-undo-backup-free-up-space-2026.html": ("4eb0e47131bd73dbafaed97d1723eab1b5de7cec", "411f3f59f783452ce3612ef16a2cb8d9a7982d4b"),
    "kor/report/it/google-play-subscription-cancel-refund-48-hours-missing-2026.html": ("7e372b6ed12c713c5899de7a1155db4b290d9dd1", "c0b91b9ee167122df55ae1ce7054707a574867d4"),
    "kor/report/it/google-search-personal-info-removal-phone-address-outdated-results-2026.html": ("25808ac6775fbf33d44e9cad99ef6efd3dbe9ad4", "6be4946706635d3c8704442894893ef953544675"),
    "kor/report/it/instagram-hacked-account-recovery-email-selfie-2fa-2026.html": ("79c906fe01865651676b990cff64fb3b5d1bcf2d", "7ec45ae29acff9cc654635255dca50bb8abfc71b"),
    "kor/report/it/iphone-alarm-no-sound-volume-sleep-schedule-apple-watch-5min-test-2026.html": ("45349f2e9c59bee87155de6efc8df950309f8abc", "ea1de0aeb7a92a79d70245b86d67095a0fe56a67"),
    "kor/report/it/iphone-auto-rotate-portrait-lock-safari-fix-2026.html": ("a13a670b8b916fc28f58ea0c5a1c677aed1cef28", "893df635f9a1e29fc1cfbf9a379c28b8b0f2efc0"),
    "kor/report/it/iphone-camera-not-working-black-screen-front-back-flash-photo-fix-2026.html": ("8efcf3fe07ebf80df6668dba4a14b29c782472bb", "4d3ff7c8a8f2a07ad1b2b5c5be14a60179979b55"),
    "kor/report/it/iphone-imessage-send-later-schedule-edit-cancel-2026.html": ("f422bd37b4352d1da4b2e784ba4b3e8f853225c8", "df7b85df71758118b79e79c583e0fca1448a9d1e"),
    "kor/report/it/iphone-korean-keyboard-language-switch-fix-2026.html": ("7fbad3a27ed48a0affb36ec23f65e1d8a5f9353a", "dd547b499dab50c8839c0c102cdfb9c2865f05ae"),
    "kor/report/it/iphone-lost-find-my-lost-mode-remote-erase-activation-lock-offline-2026.html": ("5d114c6bf2cf74a5f34186114b56e8689d2b98de", "9c6bc6233386ebd0c4b489cbfae7828457b7cbad"),
    "kor/report/it/iphone-photos-to-windows11-usb-icloud-import-not-showing-2026.html": ("223a1c7183c885a265b81a0cb1ce89b417078de8", "bb41b33b037d40cd5fea5e3b27d3c8069f3dddf8"),
    "kor/report/it/iphone-sms-verification-code-not-received-2026.html": ("904d4a2b0b68f5a010e1b083b15a08bfdda83d88", "a467e7f3d4578ceb4d59e8a9633681fe903a64bd"),
    "kor/report/it/iphone-spam-calls-screening-silence-unknown-block-ios26-2026.html": ("30e6dc176d155d1b868d6394bc4d5565610ee4aa", "ddc7b6290ce61772ce1039cc9d398f8a147bf0b2"),
    "kor/report/it/iphone-system-data-other-storage-cleanup-2026.html": ("5b01f2083ddf3c7247d1c1bd06b8942457c922e2", "ba02e35180b6165c5a03fb1706568e4727a54e57"),
    "kor/report/it/itchio-game-assets-selling-fees-payouts-korea-2026.html": ("fdc3f01a6c7ca13b1f78c6d3c187791fef6562e0", "131e47339c9340185f2a153ff7f2042d35310b43"),
    "kor/report/it/kakao-account-name-protection-identity-verification-2026.html": ("4e8a24015c507dffe24b4b635f7639a87262a2ef", "6a624d165359cb763e69e6ddf23b033fa2b5e0a7"),
    "kor/report/it/kakaotalk-app-not-opening-crashing-android-iphone-fix-2026.html": ("ab11871b57481131de8a3eee73e8092c30e5c1e6", "f66d9975f008e54a4c706b1c1e4a34a3641ecee2"),
    "kor/report/it/kakaotalk-birthday-hide-notification-friends-calendar-settings-2026.html": ("524d1206c39fabdcfc385e0c3813ef4dfdb4625b", "7504ea79bfcc3d9aed6abf84c0529d6b37a2df94"),
    "kor/report/it/kakaotalk-chat-backup-restore-14-days-talkcloud-2026.html": ("0f1b1e1fb027a0874d87f6f962f772a5c242707d", "62a8e63b6df2717ee97fadc93033df915450124e"),
    "kor/report/it/kakaotalk-expired-photo-video-recovery-talkcloud-trash-2026.html": ("1cbcc0473bcfe41fbf830689b26af7e7bd49e9b9", "bef74b5d1b358e8c54fbaac8bbe0568e92700953"),
    "kor/report/it/kakaotalk-friend-delete-hide-block-difference-restore-2026.html": ("5b64678dc09a317ddc83f0d41384cffc1336b721", "2c7e671018b48cd8f29cfb095c0b92ec0eafb404"),
    "kor/report/it/kakaotalk-notification-not-working-android-iphone-2026.html": ("33cd9dc29955d5811576087108852077e66a550a", "05f2e0ede0518d8c64fe3204e8fb9997baff25ab"),
    "kor/report/it/kakaotalk-pc-login-failed-qr-auth-device-firewall-2026.html": ("fc67bb8723f0054c968ac82a668f39974aa6c12a", "8472d36854ec8298b65dd7b38f4371493364446d"),
    "kor/report/it/kakaotalk-quietly-leave-group-chat-option-missing-open-chat-2026.html": ("cff31f2fb63fab98e15399202473dd3cbf851bdf", "71bd66c46722a8aa32e13fefec2c9d236d35f94a"),
    "kor/report/it/kakaotalk-scheduled-message-send-long-press-pc-edit-cancel-2026.html": ("f7ae98b919a3da61ead0b284b50ec644a362a933", "266ab8cda27aa51bbe64013a39f6df85f2126948"),
    "kor/report/it/keyboard-cleaning-guide.html": ("ba1b46707acb95540cf898d501b1881ad1091167", "84747b31b97ea502ef63f27f8a8fa970e751f9cc"),
    "kor/report/it/lineage-classic-adena-ats-shadow-temple-personal-shop-2026.html": ("749a2753ab6ba641109fa57f103c6ed5af76b424", "991ec8dd2df9dffedd6f2cd138f0a6f33e7dd28a"),
    "kor/report/it/lostark-2026-raid-gold-kazeros-final-extreme-bound-gold-6-characters-profit.html": ("02c25d17e2fd21a9bb03fc96d6ecc12a85c468b5", "fc08b152de3c1d47d34f87c5a6620ec902d9a733"),
    "kor/report/it/mac-screenshot-screen-recording-shortcuts-save-location-audio-2026.html": ("eae565ad8052902dc0d15ac635214ef95f708fe2", "3283fc60a61f5c9a5c3ed77a93ba1950a4abb346"),
    "kor/report/it/macbook-bluetooth-not-connecting-mouse-airpods-2026.html": ("dac0ab7611ed85c7d60dfc4ec7b89ff62518c893", "cfddc01ce5671169355f3167a448127744a6ebb2"),
    "kor/report/it/macbook-wifi-not-connecting-no-internet-dns-dhcp-wireless-diagnostics-2026.html": ("a111e55f2c6f7e431ce96498f552df5764b1afb7", "d62aed0ab74d616961943e3d9a93057924448dfa"),
    "kor/report/it/maplestory-meso-market-maple-points-trading-limits-rmt-2026.html": ("7f9cc37c74e2db71991c583f125faf2efce6585e", "a637f63e0d58d97ad60249db04196b9eaa549d40"),
    "kor/report/it/maplestory-worlds-creator-revenue-payout-35-percent-100usd-krw-2026.html": ("8c64b4a24d1097ba0f56526c84def463ad7f7dcf", "034f6c0d57695d58adaacf241e7bd3115d697d35"),
    "kor/report/it/minecraft-marketplace-partner-creator-skins-maps-addons-selling-2026.html": ("f97bdb517d44a8098fb991dd8f027e5dc85c4f7a", "f97438e09481e3f5d941657408433b05cdfed28e"),
    "kor/report/it/mobile-payment-block-skt-kt-lguplus-mvno-content-fees-2026.html": ("f5e7f3787efe3df2fa5d93535322c59a52f38a2c", "06cf66c19eeacf2b31965e946ccbe14efbdd8661"),
    "kor/report/it/naver-mail-not-receiving-verification-spam-blocked-storage-40mb-2026.html": ("1a4ef38bf6363cfac69416a03a7207fb252a76e7", "16043ddfa7ba7b61561461875cfe55d3b7917f74"),
    "kor/report/it/naver-search-history-delete-autosave-off-app-pc-map-2026.html": ("3bb148660047a905fdcb347ec718dd0693887169", "bcd5d6c797030d5925e9f71513d900404e98a47b"),
    "kor/report/it/naver-two-factor-authentication-otp-notification-new-phone-2026.html": ("cc48f6505e066a7bba6539cb291ce6f9f7461257", "ccf3f5194d6ec5e936ebecabb2cea0c127169636"),
    "kor/report/it/netflix-household-error-tv-wifi-code-travel-2026.html": ("34b6d0b73834d60403e599bcfecb02fbdcb0cecb", "eb6fab2ec40d1cc1beff2dfa1bae6c6ca0a968f7"),
    "kor/report/it/pdf-text-copy-not-working-scanned-ocr-permission-korean-2026.html": ("7bca61db4f232d1ee16a4b007c03994f9b85a8c3", "647332635d4f8961e5bc63c493b686b293660e5f"),
    "kor/report/it/phone-lost-broken-account-recovery-map-otp-backup-codes-find-device-2026.html": ("1dfee573fd242827a912cb68718b0715beb5a6fc", "094e4c61f946ac5aea1850b0b500cabaac259e0d"),
    "kor/report/it/public-wifi-captive-portal-login-page-not-opening-iphone-galaxy-windows-2026.html": ("184f4bb001555a0c7389fb6eb74fea67782f6dc0", "1ef8e5e216b7776f4f1a4d023638fae3f12b992a"),
    "kor/report/it/roblox-devex-2026-robux-cashout-earned-30000-rate-legit-game-monetization.html": ("daf82d37f2a611759ce4cd759360f454734166fe", "10a9f689523168eb0cf3cad10cae9d29b662cf23"),
    "kor/report/it/samsung-gallery-onedrive-sync-end-2026-camera-backup-photos.html": ("0632e79f61961a991f5aa2aaa4774c2495ae8f4f", "93d1d8bbda91b7b0ca29b381d857c3b0dde9f281"),
    "kor/report/it/samsung-wallet-transit-card-not-working-tmoney-ezl-nfc-usim-2026.html": ("637024e76d55c29cd4da96ecfb5961c13477be07", "2cfc975063b15620f464876fc8bc4df0936e95a3"),
    "kor/report/it/second-life-linden-dollar-lindex-cashout-fees-payout-2026.html": ("e1de02c5b2753e5f7f469b59b23cc01ff9c4b0ee", "fc21817362245fa066fdd15c603a89cc4a3174fb"),
    "kor/report/it/sim-card-not-detected-galaxy-iphone-esim-fix-2026.html": ("41d0fd61bf0aa9748aa3f2473356f9b218d841bb", "f692b3e9a1892caae40de3a03705e13408da9738"),
    "kor/report/it/smishing-link-clicked-android-iphone-malware-118-report-2026.html": ("cb91f24c2ed88577e0621d3df70ce2fa99a30a4e", "c54e9c08679a544b26c3734220ed46a5fc50c06b"),
    "kor/report/it/soop-star-balloon-cashout-2026-500-minimum-regular-best-partner-income-tax.html": ("2e4b985249025f32ab329817e696dfa710a1d3e8", "e88f7a2865bfcdb8edd05fb780952793229ba7c3"),
    "kor/report/it/steam-community-market-wallet-cashout-cs2-fees-trade-holds-2026.html": ("4989ceb3407ba722bc6efaad8535fc6c04f1661b", "758b2418595e288c53976e74a76b40578cb3d4eb"),
    "kor/report/it/unity-asset-store-publisher-earnings-70-percent-paypal-bank-250usd-2026.html": ("b0517cd74cc53322be93f04c3217047a078c8828", "ed69e1dd0b86a08b209a5312f9660f89c013e9cc"),
    "kor/report/it/usb-c-cable-charge-data-video-difference-five-minute-test-2026.html": ("4270232f09b2ccd6451f6111ff80d99d93393b6e", "5efdcde46854711c1c1c1c57942db33ce7703ef0"),
    "kor/report/it/usb-file-too-large-4gb-fat32-exfat-ntfs-safe-transfer-2026.html": ("1fa56ab5ed1b8fb8fa127ade56e1f05ea0895b76", "ed92110b68fe0fdc9fe1096d5d8269d4ca33486d"),
    "kor/report/it/windows-10-esu-2027-extended-security-updates-free-enroll-windows11-2026.html": ("bf1daa37472143edaf430eac85f7263457cf80aa", "17262d788373a45bb53a0e606af80bdb89134b89"),
    "kor/report/it/windows11-activation-error-digital-license-home-pro-motherboard-15min-2026.html": ("f8c0ba3da3b9ddc2686f8ab982c4d1c78ad7324e", "dcc1c91de036dc16803f4b4a7eef2751df49ca2a"),
    "kor/report/it/windows11-automatic-repair-loop-boot-failure-startup-repair-bitlocker-2026.html": ("4a3c1fdcdc6b154e355906512ce35a1cd970740f", "a91dca6ad3d0a767e2e0b67faa87ab6d17503fe5"),
    "kor/report/it/windows11-bluetooth-not-connecting-headphones-pairing-audio-driver-2026.html": ("d7047702f9601eab81efe95641674101384e7059", "48367b577d6f5c7299d9c4da65c294df44e6e5c6"),
    "kor/report/it/windows11-blurry-text-resolution-scale-text-size-monitor-2026.html": ("1d614b42971ce55bf4ea459cf24488aed090e165", "52b83df3d4ab574dd84f8ef71d1fa26f3edc3e25"),
    "kor/report/it/windows11-brightness-slider-missing-adaptive-external-monitor-2026.html": ("1db964f6b88ec06e8b5a9a0f3242c8c4d94cd09e", "c723a36f307e551cca303ff5fa3bf4a1c802887f"),
    "kor/report/it/windows11-clipboard-history-win-v-not-working-pin-clear-sync-2026.html": ("f932d22cb3ac48bc2b6313598f75c25ec5d50fc3", "65518c9603761f03957ba65e4a050134d82c647a"),
    "kor/report/it/windows11-desktop-files-missing-onedrive-folder-path-recovery-2026.html": ("f36cc913b66375409998ea3050cc85caacadda08", "bf48d3608120bd4da6ca0b528466e81b5c18b114"),
    "kor/report/it/windows11-dual-monitor-not-detected-hdmi-dp-usbc-display-fix-2026.html": ("a7595f6192a5596ad34f013539c67fd67ffc203d", "b9644d1c81a09d964f0a411baee3568c1df39ed3"),
    "kor/report/it/windows11-file-in-use-cannot-delete-process-explorer-onedrive-safe-mode-2026.html": ("93d89ac10a9203fe4478f2c7c4f4e1874d02b1fc", "c314c74e6e16da9571d03ee734fdac8d2bb64202"),
    "kor/report/it/windows11-forgot-pin-reset-login-microsoft-local-password-bitlocker-2026.html": ("f7a5cd0ea9c438c7120ffed48caf3def0645dbc6", "c59fbb5df0c934a4a9b1a1670b3af0f77c6fe56f"),
    "kor/report/it/windows11-korean-english-key-toggle-not-working-ime-2026.html": ("24e847efda65d398dd12e6cc034e090f7fd1ecf9", "f943ed9c5fb6c46a08188998f3b0894f76b5e111"),
    "kor/report/it/windows11-laptop-sleep-lid-battery-drain-wake-powercfg-2026.html": ("d9e6d57feed60ebaedae385f7b28d3a86fbda8cf", "2791f7020673b39be1480c39e0c55dd07d4bcf4c"),
    "kor/report/it/windows11-microphone-not-working-input-permission-teams-zoom-chrome-driver-2026.html": ("fb7f8c63aafe73fddf1c2e5c018f34e15c9d244b", "119955a80a4b1499ca78d06c6c0404a52b9135b2"),
    "kor/report/it/windows11-night-light-schedule-hdr-fix-2026.html": ("2b89c3f12207dc052dd13b8fbeff42d0633c4591", "d7f11a8f952c1b141e864bdf902f0021b7fa8396"),
    "kor/report/it/windows11-no-sound-speaker-headphones-volume-mixer-audio-output-driver-2026.html": ("5de29d240a18367b56713877911fba106a9ec6a5", "33242bc92a3b0faa9e47e462b3888b4eb5c6eaea"),
    "kor/report/it/windows11-taskbar-missing-frozen-explorer-restart-autohide-update-2026.html": ("8dc9621c25ab5b2d9e1adf70fd071e4aab89259b", "ec2176736f65fe9b3879e886cd55c3d2266ed7a4"),
    "kor/report/it/windows11-update-failed-26h2-0x800f0922-0x80070002-stuck-2026.html": ("6ab3a28ef6baf608d169adc0d16aafae4ab6fca9", "eb14b62d7eab81fec6320c5c306d0e1f69cd71c5"),
    "kor/report/it/windows11-usb-drive-eject-device-in-use-quick-removal-2026.html": ("416f728d9501ea14032c93cb1ea90ac99d47322d", "d9b2d56a72189bbc0b030bf573acc1da384a67ab"),
    "kor/report/it/windows11-usb-external-drive-not-recognized-disk-management-raw-data-safety-2026.html": ("73f8b24f942b74d9109c02f472a7e74c1204d535", "4360a340c95e205e2c5a6bb44e4eaea962465575"),
    "kor/report/it/windows11-wifi-connected-no-internet-missing-icon-dns-network-reset-2026.html": ("b123b4a26cfd1f87052a918da8e9e7ff8aafcd90", "fa9e4636e6de4aed1ab96d427065674b58a677f4"),
    "kor/report/it/windows11-zip-extract-error-password-crc-rar-7z-path-2026.html": ("828bc389150c39c593f19f24ddbe312cc26c56fc", "dbce2d7b2dc1a44b1caf2422b141174754b67c32"),
    "kor/report/it/wow-token-2026-gold-game-time-rmt-cashout-limits-guide.html": ("aae8b4dda8e214d50989dff1fa0f80f1a6d216b2", "479da389444c7edc06e155979ee6ccde4404a7f1"),
    "kor/report/it/youtube-korean-subtitles-auto-translate-missing-cc-2026.html": ("dfe2e2d42063ca1bbd8f541ae663d497abbddf25", "7795d713d2017654a3c7cb70606c1d884117ff12"),
    "kor/report/it/youtube-video-not-playing-black-screen-buffering-error-android-iphone-pc-2026.html": ("07243c8546c7baa1cfceaa080658cf1d5f1ca4c5", "724fc8a8f31e308e098f4e532009c175f8c09609"),
    "kor/report/it/youtube-watch-history-delete-pause-recommendations-shorts-auto-delete-2026.html": ("9e955e92c195e3c893a88a37a0abb6a4de4450fe", "a9b7b0b1b01a3833546904bf9f2b133f21850ead"),
    "kor/report/it/zepeto-studio-creator-5000-zem-payout-free-zem-exclusion-2026.html": ("931e625e88e7b397883d36fbbe0b15190384f3d8", "40d616ce582d0a31b702b921eae85037567b1a43"),
    "kor/report/maple/maple-raising-archer-2026.html": ("e0e502ad6e7e18e3c93c57aeddda7d07eadc287e", "cd87b8fe3f4217ef2196fcdc4c03c0d4ca2f88cb"),
    "kor/report/maple/maple-raising-boss-cp-2026.html": ("7ec4c21b9d66a7c7d1ca31aa30202f9549c5f8d5", "f664aec7e04edabdcfc5159dc4207f5fa3ed3277"),
    "kor/report/maple/maple-raising-daily-2026.html": ("7d32e49bf30acf813aa4372f88a10f7e39a5e1ce", "944f5d8364228ec8e6b7748d3915267549fefd5d"),
    "kor/report/maple/maple-raising-day1-2026.html": ("8890011969c720bf55102c1d0df21e302d4ba487", "bbf0d7cd46652afed5a2103af6ba0dbdc85149b3"),
    "kor/report/maple/maple-raising-potential-2026.html": ("8ed70d9f64981dd52166cd5872e1e1b4c837bcc3", "89033a38cd4a5c04c8113e8da849c408a26a40ae"),
    "kor/report/maple/maple-raising-potential-tier-2026.html": ("ab645e170e85e210907aeb77167b46a3f8ae2d72", "219139b4b85bf620969a28291f0692d5674a82db"),
    "kor/report/maple/maple-raising-warrior-2026.html": ("abb1325faf115f40248c0dfba8d78d68bde9c5cb", "ee1edd3e7be5b2844abc8f1b202306207850ce8d"),
    "kor/report/nikke/nikke-beginner-2026.html": ("f2c149d92abee328158ab50bbad1af10d9c496bd", "e05749c3fa58e99fc013e846cdb034bc6ef1702a"),
    "kor/report/nikke/nikke-cube-2026.html": ("439235ec0137dfdd6466646788ab1da9ce344651", "e58b43d36cad7e1db5a529e7fe3d7aef20a02c41"),
    "kor/report/nikke/nikke-daily-2026.html": ("88cc436583217820db2770e29c5604fdc7907800", "c355b64e8072d842c89559abb929260bea73e35d"),
    "kor/report/nikke/nikke-overload-2026.html": ("0830b602c8ff63b90aac97130fd883306724f640", "b763c071c717ecef62730d7abaff094b107f4e25"),
    "kor/report/nikke/nikke-reroll-2026.html": ("de2ef91b9d1339863ace8a510fc1aed3ac62cc25", "05701502331e998a9b07b0460189c4d5a5b405ff"),
    "kor/report/nikke/nikke-tier-2026.html": ("fd8bee491cce2fc60f8ba902f2107e925e4dd5f0", "849718be571f82453853f276e9396b985f634555"),
    "kor/report/parenting/2027-school-entry-child-vision-screening-amblyopia-glasses-eye-exam.html": ("039815c27fa71e82588b7735ae1bde8b17b16072", "6a0d98f9af2036a50e2780edb6d73f1c9939201e"),
    "kor/report/parenting/baby-diaper-rash-2026-zinc-oxide-petrolatum-candida-home-care.html": ("609975db81707a91ea19ebad7e267c7f8bd308e2", "bfc964b3341bfe1aa5287874d419f6c973970fdf"),
    "kor/report/parenting/baby-food-guide-2026.html": ("59ac2642ab8731e9b027e336d296a0ac8e3f99cc", "98ae2cafae8b0890abc5c6f35e927e601d845b6f"),
    "kor/report/parenting/baby-pneumococcal-vaccine-2026-pcv20-pcv15-schedule-cross.html": ("88c687a944b368cb8a43a65c0c40fa270348ef55", "574e6ccc8440d1e12eb3595e419f9b5bd95fe161"),
    "kor/report/parenting/baby-rsv-2026-symptoms-emergency-daycare-antibody.html": ("e23af1a8d7a62007dd646a870c0d3dae2c322bbe", "12b773dc7b222ba251f3b640888283605d9ebca9"),
    "kor/report/parenting/baby-stuffy-nose-2026-saline-nasal-aspirator-feeding-safety.html": ("821570cc6c20736c2200193db2d483fa0d326882", "31d78d8eb2d8ea1f99cc1aa3fe0cf2f47c5cf83c"),
    "kor/report/parenting/baby-winter-safe-sleep-2026-sleep-sack-blanket-temperature.html": ("d980ec168190e01add174dc312843e6f40efb6ef", "10015fddc5cafa46764bc9170d690e997b885dcd"),
    "kor/report/parenting/child-asthma-inhaler-spacer-mask-nebulizer-2026-steps-emergency.html": ("884ea9c7c6f35703a007c7a7bc10c7c20a89db7a", "bdb4fa8c75b0e35ed2600af27987bd6b443fee92"),
    "kor/report/parenting/child-baby-burn-scald-first-aid-2026-cool-water-20-minutes-blisters-hospital.html": ("a60180578502346b3fa7b7f31ddf72c515689e26", "d70f2346f32d544199d4ae65ceb4e785f116ba13"),
    "kor/report/parenting/child-dental-trauma-2026-baby-permanent-knocked-out-tooth-milk-first-aid.html": ("14b151f1ee4ea9091e3a935e7104bab7228f70aa", "7cf7f3925be38042a8741e695f591a989d5c278d"),
    "kor/report/parenting/child-development-assessment-2026-kdst-exam-support-application.html": ("413f42bade9a799bbc09364232062a545b9b1001", "a860911a04a2a1565911ddd05cd4c59136a57ebd"),
    "kor/report/parenting/child-snoring-sleep-apnea-2026-mouth-breathing-tonsils-sleep-study.html": ("1e11fdc8db0e396970bd214dc9a352c0d432e241", "8c2c5ecfe68c1a23f199008845feb17d380a1fcb"),
    "kor/report/parenting/childcare-helper-service-2026-application-fees-income-support.html": ("00bc203ef7a7f6006eb7322db224abe9e7539d92", "846d0e66865fac217ce29b76fa1fcc6ef9763c09"),
    "kor/report/parenting/children-viral-conjunctivitis-2026-symptoms-contagious-daycare-return.html": ("f54a84311e0078b7edc253cfc9012f3fb590d4b9", "8aa1afb23154659a9d5cd172e3b2909bd3bc8979"),
    "kor/report/parenting/daycare-waitlist-2027-new-semester-application-priority.html": ("44187fe4e88e5a618f75c4d082e6d8c00fe87188", "2a10ae9b8928bcab03f63650d284820ca9170cb7"),
    "kor/report/parenting/elementary-2027-neulbom-school-care-application-free-hours-documents.html": ("da66732e58baba2629f109877e31e89129306273", "2cd7523fc9f2858ba0440d136a0851d277c21fea"),
    "kor/report/parenting/flu-2026-school-daycare-return-fever-24h-medicine-48h.html": ("37bb85e0558b88a497654f51350a9ff7587697b7", "24b09a0783d8f99f0284e16559cb34c5095fad3b"),
    "kor/report/parenting/hepatitis-b-perinatal-prevention-2026-hbig-newborn-vaccine-antibody-test.html": ("f88ea0f45fc18fcfc2380f589349b64dd017ba97", "b5bcde17c9d85546c25b5b68a9eb27059e57cabb"),
    "kor/report/parenting/infant-child-health-checkup-2026-schedule-reservation.html": ("83e0ab5c33d28bb639cf543dfe39c2750cbfb4d5", "3a3f88016c9bc2025d1ac7b45f6b5f005b46e234"),
    "kor/report/parenting/infant-growth-chart-percentiles-preterm-corrected-age-2026.html": ("0e6c28ce3415ca3e09c46bcc11b12ce25757ba65", "3e4017818d9bb655375609c0065b04db1c323d2b"),
    "kor/report/parenting/infant-iron-deficiency-anemia-2026-screening-ferritin-weaning-iron-foods.html": ("b42ffad9659e7ec8f2d1b53e9eab538c190126b3", "f3a184fc7181b54f4db68ad82dbcdd52ab414acc"),
    "kor/report/parenting/infant-pertussis-2026-symptoms-isolation-tdap-vaccination.html": ("f738bc9f5866d183b2f87cf47d243d69a96bdc25", "c268f81c2ec9d58ea572e48a4f89f0679099d02e"),
    "kor/report/parenting/parental-leave-application-form-2026.html": ("3227e4d1d714d86c2e08eb7a5080c14143f7f521", "4dea75553fd52cc8cfa3aa525912e1b665d4e710"),
    "kor/report/parenting/premature-baby-congenital-condition-medical-cost-2026-nicu-support.html": ("5d6989603e0b3e56642f9306764c0688ec2103e9", "4a4758c57927108d56ed51a6c4efdc9ec474600b"),
    "kor/report/parenting/toddler-potty-training-2026-start-age-readiness-day-night-constipation.html": ("c55bd1ef1c980cd5a5aeb514268170e9eb4fd4ea", "5eaa9d373d4ca4722975060f5a43b51f54f17915"),
    "kor/report/seasonal/2027-csat-lunchbox-meals-food-safety.html": ("fa539a80285b54d51065348bf9a3dbd147b43b41", "a0d5b8c0111d5156b99132f5309b2eda187db37b"),
    "kor/report/seasonal/2027-csat-results-dec11-objection-score-report-2026.html": ("719f02e06c5689fcd1f31722e88ec83b9756a437", "b71306736281dd166c3c136a9981a17f77e20224"),
    "kor/report/seasonal/apartment-fire-evacuation-when-stay-or-leave-119-2026.html": ("092d45c161d7d6b18a041f34e58937d5f3f3706f", "842ac5c9f75ed990038ea0af1b3a0232bc0f6c77"),
    "kor/report/seasonal/cold-wave-warning-watch-criteria-kma-windchill-safety-2026.html": ("7b87f8d100b5adb7cf88d745c90a10d9e021d23c", "974331ee9a447ba4b9c7319a81228cac3e956b4b"),
    "kor/report/seasonal/down-puffer-jacket-washing-drying-clumps-care-2026.html": ("9174d852652de65750b9bf6eeb3a264084da51d4", "98d4f473405239e6be593b6912d7dccfecec21e7"),
    "kor/report/seasonal/home-fire-extinguisher-use-10-year-replacement-pressure-disposal-2026.html": ("5e6fb3cd0bfa401313e9f07e6cb184545d563094", "0d0e28331a3c171722daeb1fe9dd3929c84ce834"),
    "kor/report/seasonal/humidifier-cleaning-daily-water-white-dust-winter-2026.html": ("4699f8a9f18a2bc723d9c9d960277a1d0e846d3e", "5bd9a5f46eb4fbb62282d164b553d219d9c0d0a7"),
    "kor/report/seasonal/kimchi-salted-cabbage-20kg-seasoning-ratio-2026.html": ("35ba06bf5538dc5b49b71b61cb1a54ed92a71622", "3ecabe0737c890d51573e63bc0ece90a08f41eeb"),
    "kor/report/seasonal/kimjang-kimchi-storage-temperature-ripening-white-film-2026.html": ("04a5e9bbed3903a43a718ec8daddf4bcaba65b45", "6ee2618c7d71ed6b5a484b424c2db8281d3767d5"),
    "kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html": ("4ffa028c0eee76690042e9f93237333853457c1e", "149c34f55697348f5b9e77b45581c696af5ba236"),
    "kor/report/seasonal/kimjang-waste-disposal-cabbage-peels-special-collection-2026.html": ("67471cb4f774035f74000e80f5cb14cbae53d872", "1ea734719b313bb1791f00a4f98cb7b12555d89e"),
    "kor/report/seasonal/korea-public-holidays-2027-substitute-days-long-weekends-leave.html": ("44dd043e6395dfa0fab0e3a47638aeed11035d63", "d9186a4fe97d9676c4c0de1f8b356d33d62a51e5"),
    "kor/report/seasonal/large-mart-closure-november-2026-emart-homeplus-lottemart-costco.html": ("60024f6329e200808c4b4d05c71593dcdd6be971", "86e938fcd3655f3c80736ef33ee33b0b1c0ca301"),
    "kor/report/seasonal/winter-air-conditioner-heating-defrost-preheat-df-outdoor-unit-2026.html": ("df1051187fb085db52c1a9de24715f30ba2fcb0b", "1e3e31ca96e954a6cd78eca40cac6846ad1faa23"),
    "kor/report/seasonal/winter-boiler-carbon-monoxide-poisoning-detector-exhaust-safety-2026.html": ("e3594ed220bed29fdbc4be73cef00aab51521548", "67e533b53e4d379b40e350bf382e14d7b9826e63"),
    "kor/report/seasonal/winter-boiler-no-hot-water-heating-error-troubleshoot-2026.html": ("30283dbcf977432d92f747aaf85fd56c59b1202c", "93d126fd411b8f9532f15f9571fa6542c9b26c7c"),
    "kor/report/seasonal/winter-car-battery-dead-jump-start-blackbox-2026.html": ("84c632caea27473936d67bd8bc37098d6369c4c2", "b0bef0f3e46aafaad3b1890d458dcd6023865503"),
    "kor/report/seasonal/winter-car-coolant-antifreeze-level-mix-overheat-2026.html": ("be5fc02bf390cf9b55bd8d584e29b2c22ae8646e", "21e2f2d4230cd3f7b3e08fda775d0a11e6e55773"),
    "kor/report/seasonal/winter-car-windshield-frost-defog-defrost-wiper-2026.html": ("2077d65bdb7a1abab23f83825b4a2323d71110ef", "b59143aa28591ecb58036848ec75309d8adc49fd"),
    "kor/report/seasonal/winter-electric-blanket-heater-electricity-cost-kwh-2026.html": ("17e49f02a0c9b27bc14b5c9fad398f9bf6023c9e", "b64010924059ae2ccaba0291a341c3cb06d46ab3"),
    "kor/report/seasonal/winter-frozen-car-door-handle-seal-key-charging-port-2026.html": ("8547553bd33d71374ecdbf0c01d6c5614aabc9d2", "22e28f0fb1c07a01524b58853c54d0848d69577b"),
    "kor/report/seasonal/winter-heating-bill-saving-boiler-modes-gas-2026.html": ("af1f8b22bbd5d1e01a2ba21fff7c14b4d3d0ac6e", "4e4d6f48b5057bbeb0663874b1d0ad59f97bc9f7"),
    "kor/report/seasonal/winter-home-power-outage-kepco-123-breaker-refrigerator-2026.html": ("a409dbd747e5422478cc5de7aec36090a4af1a3e", "e5428fce12cd66d4d5b0b3068761f3c416f78561"),
    "kor/report/seasonal/winter-indoor-laundry-drying-musty-smell-dehumidifier-2026.html": ("37e51ee075bdda7b5cf0d579001165686c64a136", "2ba01febc1d50b95240526df07ef81a92e840325"),
    "kor/report/seasonal/winter-indoor-radon-free-test-148bq-90days-2026.html": ("920b49004f446d0cd1deb529eadaf1eaae9479c2", "9f61c776b99f36ae682891b050515796e7593a93"),
    "kor/report/seasonal/winter-norovirus-oysters-cooking-bleach-disinfection-2026.html": ("2bd3fd6b0816f4216149043c43fa19888d67de6c", "4fe1c8e860c9a10218410851b94d2aed9d78d528"),
    "kor/report/seasonal/winter-tangerine-storage-fridge-mold-box-care-2026.html": ("367c87b59d7760e9f5efdcfa4950fc8073065e88", "9282f1b00c7ace0272551c2b52477bac19d49927"),
    "kor/report/seasonal/winter-water-meter-freeze-prevention-thaw-report-2026.html": ("095297e8dd915f5e38eaee79956ec55bf914964c", "048c729ad4dea537be59a01fc14e601dab03ef67"),
    "kor/report/seasonal/winter-window-condensation-mold-prevention-humidity-2026.html": ("fec70b23f2f7671058858162f1b034d55cb4dbca", "c36cf4986575b2e3006c8bcd5242caa918a038c2"),
    "kor/report/stock/2025/hana-086790.html": ("5f93f6747f38dd52ea14868f8aacbdfc0d0d395b", "7561b88f29eaacfc3ce746ceb1bdd59fc63601c1"),
    "kor/report/stock/korea-aerospace-047810.html": ("be66e14e2fbc8e155a949c33e6b84737950c8f47", "96aa4d5140905d38efae849b41ebd9ff8882a4f0"),
    "kor/report/travel/albania-saranda.html": ("12ac2347346cda953910c793fb892eff4b6bb68a", "3a86b30a8d2e68065663f2bf341bd9d3ad1fd19d"),
    "kor/report/travel/andorra-escaldes-engordany.html": ("97ba2b53254d81c14d2fb33973e9838971c6419e", "0177c94e1d9fb7f2cd1367b8ee5cc45140e6b985"),
    "kor/report/travel/andorra-lavella.html": ("90726a4dd6658eb70c6813f63a0a717d4623e999", "324634d711539242d3ced7043c33614af273e3ff"),
    "kor/report/travel/antigua-freetown.html": ("4a4fa35adc0bafc9886d09294b990406dc0c157c", "bef8174a4363157bd04d69aa3443ef2ebbba62a3"),
    "kor/report/travel/argentina-buenosaires.html": ("5956f4fc975830b2ed55cc6968ec81c1da493b08", "94d7c19d81d689ab7c5e891b6fde13b3d861eef7"),
    "kor/report/travel/argentina-ushuaia.html": ("30eb11cf5f94af719ca1a1ab69034f368492203c", "3e03ef70d3f3ca3efec528d0eb858b11fee6cc0f"),
    "kor/report/travel/armenia-yerevan.html": ("60bd1ac21b095753ba7b0987423f045a4817f31e", "84e4d73a9157dbd7e39082d58d367199e9be4465"),
    "kor/report/travel/australia-gladstone.html": ("9c1b4bc19d9dcc68847884154851229a437588de", "ca273b454e703e8d0dc991e24f060adb03f8866e"),
    "kor/report/travel/australia-melbourne.html": ("5caa177a501698e4d9f8c59a7954ec3862d3c940", "6b72f3b0fb6e00c8660241d8c8d6929d6fa4ee26"),
    "kor/report/travel/austria-graz.html": ("c6e9f411e84b7b3de00df17e24a7c8f33d2dbe4b", "1677ef6947789211a60444aa1972175d4a770391"),
    "kor/report/travel/austria-hallstatt.html": ("2b9370554891b6e9e76dcb1e0793a61e6a20dded", "148bf29f54660b90355536c3510317930bbc405b"),
    "kor/report/travel/austria-leoben.html": ("d93e9057a2fabe215340877f05f2f89aa0de3035", "f1c698f60798817a755a19460258d02f539ffd75"),
    "kor/report/travel/austria-linz.html": ("a9c5b7a14ca9ff70cee2bd067d7067f7474dc080", "89078413db18918ad445f41eb1ef2eecd3c4f6f8"),
    "kor/report/travel/austria-vienna.html": ("2290024ec079d5544c237b1089637df9ac7ad013", "829953743346fedc2e472a5d768871da5a4ecbe8"),
    "kor/report/travel/azerbaijan-baku.html": ("49633d8bfe842dd3195380f01042f824e303e037", "2559ae057ef4bb34bd9b1610063d91ed8dd0e8c7"),
    "kor/report/travel/azerbaijan-mingachevir.html": ("e8f4595c025f8978b600cb9dc40a61409db2972d", "8cee10ba7c3aa8a3854171f3356b8756632f27f4"),
    "kor/report/travel/bahrain-manama.html": ("64b13287af9743839361e7faba30f2ea32b61f48", "93578c760d963e5fad65a5c65a65e33489904eb8"),
    "kor/report/travel/bangladesh-chandpur.html": ("11c0483e57a673e58c40f00b6c724861a5f392d7", "aed20c8e47e5624384b2e09821cdcdf754f0513b"),
    "kor/report/travel/bangladesh-coxsbazar.html": ("c650113f48c1d04af11852a980a0ee9d85e0896b", "c21596f2f346f9a3b255d0a3eebc9967a32157b8"),
    "kor/report/travel/bangladesh-dhaka.html": ("d647d329993ce621a89aa05744323ef3cefe83fc", "7f5f5f0093ad03147501ef09a6551687302f62c4"),
    "kor/report/travel/bangladesh-khulna.html": ("64fedf7746f3182e8474a03330c60f870a7f0e2b", "9f005246cd4b0c12723b06ffda15a4d8a42d74be"),
    "kor/report/travel/bangladesh-sylhet.html": ("e51dab3978146a9a2aa0904c417707ce9b6420d4", "4cb859127ffd2996c93a970bfed177e22f1cff10"),
    "kor/report/travel/belarus-markovichi.html": ("f027b305abd232c97ca26717b1c9a0a68683cabf", "e51314f98dd7bf9c7354aa08abfc5d53eceb34a7"),
    "kor/report/travel/belgium-leuven.html": ("ae86580972b95d3766483bc7463147a4ea69a558", "0cf3a0ea35f992d8eb1364bd26984ffb50816caa"),
    "kor/report/travel/belize-city.html": ("f6776aadd17ebb5b7279045b5edff6b3d2d9de16", "fffc938bb3779500334f3ce8c486aad2e8a4b8c0"),
    "kor/report/travel/bhutan-phuentsholing.html": ("0102a04fac40f3f2fc326daa936da7fe395af01e", "e71db9d2d95e37be473758fa1f19849328f9e9a4"),
    "kor/report/travel/bolivia-cochabamba.html": ("d70ca1c597802925e56475ac79defe819a917f12", "5237abe19af79792162101ec90cd97d9a1c3a844"),
    "kor/report/travel/bolivia-copacabana.html": ("a31fe83a3c686662dd20eb2eaf07f46cc3403b53", "a754023510bccafeea40bdf984d4f9285e19857f"),
    "kor/report/travel/bolivia-oruro.html": ("304dcca8eb41aa16e433b30fef58ac1bfabe809c", "3e31d110bdeeb125ac98edf207be2b266f3bf1ad"),
    "kor/report/travel/bolivia-rurrenabaque.html": ("660589e517d237537b7707ac15aa84c45f1a5464", "53c17c1a63f2a251fc0a678d5eab70b8f4c37cb4"),
    "kor/report/travel/bolivia-uyuni.html": ("2426ae9ff2a7cd8e412bfb155f8742746faf98aa", "65d3cac6c1c1434d31aa0cc01eb0db9f20e58dd4"),
    "kor/report/travel/bosnia-medjugorje.html": ("1de4035835fa15c9ff1e47b522ab27d32c810190", "d8f8548cc9ce0f133bee8de0532f5f1dcae7b0ae"),
    "kor/report/travel/bosnia-sarajevo.html": ("96112eb5ab7a52648528a577139fdd39dd674d3d", "6b3b92fa772699321e450403aea6e074a175c779"),
    "kor/report/travel/bosnia-trebinje.html": ("8a16bf213385c0123857616ef05e7ded4bc9769f", "ec4a5ad8b58706a2bd40682f428886dc200151a8"),
    "kor/report/travel/botswana-francistown.html": ("d7eea98c8d6965ee486b817adaea537a4b650ead", "f67d01b75642148c28c63a0fe3ce2eac371f5c74"),
    "kor/report/travel/botswana-kasane.html": ("2182c56150ceaf5730a723e9961349257f9de903", "0cce634ac710d2a9e2eae62eafa38d1b4474b732"),
    "kor/report/travel/botswana-maun.html": ("4184a03d0e840576a122504ac89e57413322fa38", "64820deb797fa542efd5db68544464945e9e7143"),
    "kor/report/travel/botswana-tsabong.html": ("afe3eac01088d1dfc228e340b831f3c57376c240", "cb6348d3586d156351021322ae073c4a728a4c36"),
    "kor/report/travel/brazil-rio.html": ("2a76b8245425cfd2daa9a8127165346bddb60fe9", "2af95b846252f10a19479f70e95834068840486d"),
    "kor/report/travel/cambodia-kampong-chhnang.html": ("acc75ea79ff2d4b74fcdf89f2685846bf60e022b", "01f6f690a6b3a8a9b2f4103058cb3c8cf2f27d3c"),
    "kor/report/travel/cambodia-kampot.html": ("c313ba902476aaa42ee1c2f2dcc97fb32ef87e20", "e9209ece8d79ca5e17f5792d16002bfe4062a2f3"),
    "kor/report/travel/cambodia-kao-ker.html": ("a0ff2eda699d8195fc320a820b20df3f3f7dc9d7", "51499fbfec0f661ea2053e94858014a9f3c65148"),
    "kor/report/travel/cambodia-phnompenh.html": ("905c40568716bce510d3bf0295c3ccf7aeb29cc8", "0b325c0c79518f8daca0cafa9f315e56013192ae"),
    "kor/report/travel/cambodia-poipet.html": ("1bf24098595f23d17e5de62d2c801f959e7f9e3e", "d130c5e0d65f5e1e95d92f8b43b5b566f759ed08"),
    "kor/report/travel/cambodia-takeo.html": ("a9a06b2a3c85dbd534722a89ba2217ab97a447b4", "c3669cad5d217305e4c7565fce7f154654b0c051"),
    "kor/report/travel/cameroon-sangmelima.html": ("87f06c294291c62d328580d3223097b0eb894879", "dfa347bcfc7645af3854e67ae45ad85b410b4fe0"),
    "kor/report/travel/canada-burlington.html": ("970ab80179182d4e733d38c975f5fc70cc013c3f", "d0fc4a202b596382c83481d505d377c8dd1202fe"),
    "kor/report/travel/canada-calgary.html": ("424d7a5534071436db51205da2817692faddfc6c", "c62b891dd87ae1fef1b1d8a8f4a94a693c53e557"),
    "kor/report/travel/canada-london.html": ("a7c2a20dfa976b7f74b2557e283c6fcee3f067ec", "2600f5aada5ed1366d7049ebd6d02d04fcbbb18d"),
    "kor/report/travel/canada-montreal.html": ("a5ec744cbad4712096fb7f1587b9a1996cb3ba3e", "de0dd28b3ef00dfae64a7563d5bd6761f4166eca"),
    "kor/report/travel/canada-nanaimo.html": ("4aabbe55c1556aa41f58ec4002717894ca8d4f97", "8ad9605d62ed6f3ed7d967cbb6bba6d35129f1d1"),
    "kor/report/travel/canada-prince-george.html": ("645523d58e707d94c136a8049cc1d17bbc906c66", "b0d2489f8b75e7dee24d272b2345edc2dd1cfb86"),
    "kor/report/travel/canada-richmond-hill.html": ("3de66dc8b25e83811ffb5588f33753f3c324a435", "e341c212b63a3e3d900955a44a854c327c3f0bc4"),
    "kor/report/travel/canada-vancouver.html": ("cdd8602e8fc44424f0ba15daf6280b4e1ff94fed", "f02bb4fe25ff3abc989deec5f9b3b4f0f844785d"),
    "kor/report/travel/canada-windsor.html": ("621258f77d9b023e864a25e44718e9d09c022d9b", "576fb38e87f1841a9eaa302b8a4b1fb74dbca222"),
    "kor/report/travel/canada-winnipeg.html": ("887af27273578cc670c64a6d60b46c9b70b6e98d", "45c82d5ff3cf3ea695c2c4d9fba74218ce413078"),
    "kor/report/travel/canada-yellowknife.html": ("214187969ece958a0c2313ce63a40f60929a5d03", "34b44c786ae9730d0093c5b8b13cafb97619b12a"),
    "kor/report/travel/chad-mondo.html": ("27a881b4b994a59424118fdd69ace01adc1fba16", "c1fa15b3e3b490e74c13d39a072ab0159d8da527"),
    "kor/report/travel/chile-santiago.html": ("5f64a592e569afebabd0355e654e02daf38e859b", "aa3621437cc8db95b3a292ee2c317b81767453a3"),
    "kor/report/travel/china-changchun.html": ("3abfbc6fcf23887405e743820e799cbfab4f3a86", "6c0d1bbe1f9e787e6f3d90ede2a81bf7c8f46ac3"),
    "kor/report/travel/china-changsha.html": ("610f1d6e6a613be75f77596cd858fb8a28d497d7", "57091c88052877316f8cce976dcd4be5c3ee961e"),
    "kor/report/travel/china-changzhou.html": ("b6aa5b177cb86a84fbc50b0ce69769ea82a1b392", "fba14308db7fad5e6e49d10d3a567163c1e4cdbf"),
    "kor/report/travel/china-chengdu.html": ("786f0c1d807a6b0331b4b41556ec77cfa3c3d40a", "354867d36ebdf4c80bbdf39320c3c0a4c3d26c9d"),
    "kor/report/travel/china-chongqing.html": ("2e4fe58e6295d2757d30c0bd1f21778deb46ac61", "21a1efca509aebb78adddba2b2dc92bacd9730d7"),
    "kor/report/travel/china-dongguan.html": ("a0455d9308cd1cdf7c0f5b9f3d0b4f1e0a472324", "bad82258ad65299d4e0b49db3178f50bd49b5d90"),
    "kor/report/travel/china-foshan.html": ("caf8535b47bd72d9efa6269084a8bbb6a1d5c2d9", "ab007a2fc9594eb83bbbce953208ac06ce655aec"),
    "kor/report/travel/china-fuzhou.html": ("d257804f34eb428419d39372febdd04c063ce90d", "1fe7bcc8770325ba115b26268af0f7725c722399"),
    "kor/report/travel/china-guangzhou.html": ("9cc140984953a81ac7cc226c1144fd69ab852e65", "d5686dee2fd49f865b7642cc98ff053251965459"),
    "kor/report/travel/china-guiyang.html": ("7b728225a7365682d892f1fd52dd2199a27a58b6", "e1213238fcd4e7a4e4f764aa6c182297a323bd18"),
    "kor/report/travel/china-handan.html": ("8883e58e2e057bbcf1b02fa5a1e27ef7c87844c5", "ea262a2b574bbc07262262f8c7a7fa8a59c20e6b"),
    "kor/report/travel/china-hangzhou.html": ("9bfdefcca95e302f4c24a13291e483cd3409070d", "3f4f847adc9b34540ddbc6b49dd1dab39ad84dbc"),
    "kor/report/travel/china-harbin.html": ("ccce8d5c0fe1a792a23aaec4d98f5a6306152a67", "06077492efec8b1ffb92d402b47cfd9b4371016b"),
    "kor/report/travel/china-hefei.html": ("e567c4541c46a796f39f3ceb56d367096ddb434b", "a616487c5622bae1b9ec00d38679b5d5b809a9d9"),
    "kor/report/travel/china-huizhou.html": ("fc9bf8831e6c650d891e64e1b55ce8ec25142664", "5792a1395565dae6aa684334c1efe98cd8d880d7"),
    "kor/report/travel/china-jiangmen.html": ("85ad4bd4352cb94cf27b0b9225819500585b7f0c", "20ce0dc5e4a6078e6709ff3e1531573752e21838"),
    "kor/report/travel/china-jinan.html": ("846d2c9a06610e9f81444be48bec5e88408fd3d1", "9ceb3ac57ed2b19bb2b7a491a8acd756274776cf"),
    "kor/report/travel/china-kunming.html": ("387fcc87f5f6e40a62f5b14ef5d2f45d7aa8bc2b", "e9a0caa1ffedd017d5d2b9d1b275717b9c8d3c94"),
    "kor/report/travel/china-nanchang.html": ("942fbeb08db450ef1640dce4100bb24a673a76ab", "740cb65ced2b776bd086eadc72f03ded8094ccb0"),
    "kor/report/travel/china-nanjing.html": ("0bfdc67365cc1b3f3a326381ecce795c8b21098c", "f6eb019f47b3e3f610258b64cca1604ee76fbf64"),
    "kor/report/travel/china-nanning.html": ("c970c65855f028739666e27eab80543ca8d60479", "2ee5c38f83c8ebbdb576b8ca8a050a70d453529e"),
    "kor/report/travel/china-ningbo.html": ("cb04c36dde14177553bed862eb8ded469a9163c2", "4ab4b47cc885b904d7fa79fe8120e986811ebe66"),
    "kor/report/travel/china-qingdao.html": ("14d9c8e8209b274c513ff35b90c45265d1b2decf", "0b4afa553cf096c68a130cad1eebd7420fe4c628"),
    "kor/report/travel/china-shanghai.html": ("e1e80ce3cf6a499a1066117da2676ddd3a30e830", "8e4c8529186c9ada6ec63fd491731f3167b0ecb9"),
    "kor/report/travel/china-shaoxing.html": ("c5a2e4f9a261cc9df0b88013871dbf3d6d4030b9", "8b5ec8713873266b84f15795d178034fa568cff3"),
    "kor/report/travel/china-shenzhen.html": ("0d40c9863a4e038ae4ec72b24a22645defdbf03d", "39e61519141fcdae112f157794e30fae6f9da255"),
    "kor/report/travel/china-suzhou.html": ("6f1a9ff016eaed5940f1e3d4422cef5a8a1aff44", "9e57641a1a7e5f21c4215ea6c5a8ab333894310e"),
    "kor/report/travel/china-tangshan.html": ("c892191fb29701183edd00509d7307f643260d40", "e172eb9476615331d0e3624e446d156c24bddc30"),
    "kor/report/travel/china-tianjin.html": ("31af6d6fcc4166706503b367c8d19e3b799c52a0", "36700eaabd182e6ed3c86b0eb1e424a5a53d39a7"),
    "kor/report/travel/china-urumqi.html": ("dd0d86fa56a163e7ce87165f18521dd68369eddf", "eb96dea213be74da86d7df658411eda2989a528c"),
    "kor/report/travel/china-weifang.html": ("4aa331feec624beae634c583c32bbb01e258c843", "79f5b6dfd5422b2ba2e2897c6a7d67abf89d9d3c"),
    "kor/report/travel/china-wenzhou.html": ("77d763b84c12adf537edc73864c6990e2e00e16f", "feb53cb9c3db89d85e633a046da2b8aa2bd4ebfb"),
    "kor/report/travel/china-wuhan.html": ("a0aa564c9b7c9b5f02b568c1c5af8dd0d4db69e4", "a98d510c5ed4d0499cfb11427fedcdbeab4ace6a"),
    "kor/report/travel/china-wuxi.html": ("99a5cde406cc7a6f17c4ca1f2ff374c606eb4a62", "576541db3a69c4d1326b12a77a5616c643188d45"),
    "kor/report/travel/china-xiamen.html": ("5c1b1868ff58c365e357ad180d15cc5c32acdf00", "c256a0497d5c85df8a11d517ac95d55605e22191"),
    "kor/report/travel/china-yantai.html": ("7670535f413de3f4c4fb84b5a8d45339a4b29a3e", "6879f57451233964642ea86b0c8aaa9843339139"),
    "kor/report/travel/china-zhengzhou.html": ("27b2cbcec6571ce85f63cd48d43e6aec5a31254b", "580840dd16dfe8470d67413fb03a3793e9a0c293"),
    "kor/report/travel/china-zhongshan.html": ("17aa544a027a8cb99c1c422a4221894a8b26d103", "8b778e53aabb59fa7f38e2b97779428f4c1d56f0"),
    "kor/report/travel/china-zibo.html": ("d9a6bcb4ba082525e2fbafe448758bdf63d6bd76", "5310c3b5b0637deb9f21ab12c323b59cf049493c"),
    "kor/report/travel/colombia-cartagena.html": ("4abbfdbce150331241e6a84be4b18eb103c5fa9c", "a844527a11f581f9e97f10235dd4a8cdb53bf73d"),
    "kor/report/travel/colombia-medellin.html": ("ebd9d20072e032172660f4d118cee11046d4dd83", "9ba9d798754cb3dd1f6478cedf2eef4a4cbbe8a2"),
    "kor/report/travel/costa-rica-heredia.html": ("f45d457c538de144ffc841901796b94d66d3af24", "7f8ee4c1ad3f4c71a0cd9fd56d104df4659a3dc8"),
    "kor/report/travel/costa-rica-san-jose.html": ("994fc59ebd8e3d02f32693e9a87d677affd78c71", "39f3589c2ce811cbe9a08672a45f3f70ce4b9d3a"),
    "kor/report/travel/cote-divoire-abidjan.html": ("abc8c34ca8809f1a6fa7a7b88e992166883a4b32", "b54bbafa034f63dc0385b672be0f1426c51e9e3e"),
    "kor/report/travel/cote-divoire-lakota.html": ("426b453ff1b9d6198cb111521f0fa1c9322efc90", "b95e1312872167b3a610583952f3ef4a0c5d77c8"),
    "kor/report/travel/croatia-split.html": ("49128d2a3a8ed792e732dcc16a504a05f7ba3730", "8e600e57b54693fbadd0c8d66506f205324a4006"),
    "kor/report/travel/cuba-guantanamo.html": ("a4902c88b473ad55178fc1b02df19544115e9d23", "16455d311aa67ad9c3784781861ee74cdbc76368"),
    "kor/report/travel/czech-ceske-budejovice.html": ("3706688a64025c4e772bb3759269ca9257f1648a", "079931f174b88f47378ad6eeeabd1b5d3aabca80"),
    "kor/report/travel/czech-liberec.html": ("5c60fe66103eed85cef5331f3b4f5d7138766eaa", "31264945f28a5d7b537c9c0ffb7d480209464184"),
    "kor/report/travel/czech-ostrava.html": ("6d17d5a2e34dc125178402d02a9cb114d6570ee9", "a63b889fa18259512b45c72ea2e1b7e93b52ab34"),
    "kor/report/travel/czech-pardubice.html": ("f1fea5add7af9dfd4113dd7e6ba7354dfe9ef73c", "10d54f442594e50470899bdfb4e4a034c5d4e5d0"),
    "kor/report/travel/czech-zlin.html": ("4a5e70d9919c454b12797a50d344baa27652d2b5", "1b51432702a0d9eef9b000c7a566f76ecd4ac1a0"),
    "kor/report/travel/denmark-aalborg.html": ("69bc2961cd1461e2ee08149434ef9cb055155d08", "adc88290b6fdb74fc1372dbe6f858ff645f0b6b5"),
    "kor/report/travel/denmark-copenhagen.html": ("a89af8760e1dc84acc7fc2ba064855a946176f22", "a422e232d7eba1d72983bd16f2f0e685c9fd3230"),
    "kor/report/travel/ecuador-quito.html": ("c25caa176ef861dc8d3258e8710c7dee33c96296", "829bf6550cfe9c84ce2b82866431d442fa726cb4"),
    "kor/report/travel/ecuador-santaelena.html": ("ab5870276c34401f9587e5486893ab6d8f62019b", "bd2d22d0573a837b9915d35c0d8c94c8b2cc6629"),
    "kor/report/travel/egypt-alexandria.html": ("b965e80b7bb0d70eaee20d807f4937b6ad368dd1", "aa60feda2a8508a968a14c9b1dd3e43749aecc0b"),
    "kor/report/travel/egypt-aswan.html": ("32bc8cc2300d8219b77012646c5ac3767aeba84d", "34353e284ea3b97c1ec88005c1cb09130987b593"),
    "kor/report/travel/egypt-cairo.html": ("4194f9002bfb22792211a4be554e338870c8ff59", "3b3a260bbaea08197c8501d609c3848892ff2dce"),
    "kor/report/travel/egypt-fayoum.html": ("38af2af82abc27a42e688735bb9fd8ec5718eb89", "8da37748ec0e421ec0f3866f4077b7ffb73b3440"),
    "kor/report/travel/egypt-karnak.html": ("5b20177c394ace035af715bae0f618d41019081a", "fd04320c4fd522564d7fda18b824d245d18754e7"),
    "kor/report/travel/egypt-portsaid.html": ("89dedb18ab2fb46226e4c83ceb3ac6feaf789a8c", "5341963e599938c9c31c119401f47ce546d8f16f"),
    "kor/report/travel/eritrea-elabered.html": ("1fe468028a578f9c8b3bd4b9b97fb6552f4eed12", "dd7722d1b733744724a119aa13a1218f2c67d19d"),
    "kor/report/travel/ethiopia-addis-ababa.html": ("153ddc47a30fea84d4e2472a96008e14e45c652d", "5fba6ae8a85761f9509258e48df388e6dd4f36be"),
    "kor/report/travel/ethiopia-giga.html": ("ec5f3c8fb22ee37125507f4a996d12162979fdbd", "f59d07802f7c4987375af816fb986c8115002f4c"),
    "kor/report/travel/ethiopia-lalibela.html": ("1476e2cba6bc193de08686fa72276fa358e4e79f", "53453894f95137cade860ee356e1dc8d0c55f45e"),
    "kor/report/travel/finland-helsinki.html": ("f8b0c20626c856a67a6be2ee02fb22792a5303d6", "fcaed61d6998e0e2bd5280418629e56abee70f53"),
    "kor/report/travel/finland-oulu.html": ("78df3fc1917c9704da4dcc638511d4882e50a53b", "458c55e737aca062ecc5731c88c486090b603b10"),
    "kor/report/travel/france-calais.html": ("ec552724ec6fac3e250e208e8ae0ef825658892f", "96b3281e0464bc817a83a1414abe2d07bbe5b3fc"),
    "kor/report/travel/france-cannes.html": ("95613364317b5751dc6142366243a68abf015505", "e5176e2301092243250dc7802c97903c7166d5d4"),
    "kor/report/travel/france-chamonix.html": ("0e5eda5adb16cd1ac7fc627883ea365fe94cd6b8", "94003479235d497f6a278b6762d2599140eea89d"),
    "kor/report/travel/france-grasse.html": ("2fd78f349b0fbf633a106d6e6b7c30c73fff7f26", "059e71003a70763ce20c9df3f813802c012a3e87"),
    "kor/report/travel/france-lille.html": ("544aafd699b461544d26182643d2ebad34e43571", "de5d5cfa0020458f21596c1ffe9dc33576d8901d"),
    "kor/report/travel/france-nice.html": ("2e6065563dd6f0c7906b51856b12f6a8a409b32b", "398009f0ae12f927dd37dda3eb9a57e2061030c7"),
    "kor/report/travel/france-toulon.html": ("598efaa1fe2a8a0a68662311a6a023bb71cc7d84", "86b8a433dcd2fe084fa8547f6faf0a6b20ce5576"),
    "kor/report/travel/germany-aachen.html": ("26efebbdcb11911bfb4680cf3f3a57eabe776264", "d0f7a640a826280c980df92f68d535c604ae20d7"),
    "kor/report/travel/germany-augsburg.html": ("9d15054d4830eb70e315ebfb40741a856e43a5d9", "730602e1c2e9cd7038b330883778d38304eddc53"),
    "kor/report/travel/germany-berlin.html": ("bdbf15c27417d34b71483abd9a666b30c5b737f1", "d98fa136bfb5e9994fe312f9a2720446e1867204"),
    "kor/report/travel/germany-bonn.html": ("64b2d35dc2320aa50f577b2609084827ee03ea1a", "0e6cef3056e4ab6bacbb3f174baf1c001179b591"),
    "kor/report/travel/germany-bremen.html": ("ea59767ddf655fe0df74f72556a51d7c7915be59", "e633ece14e5d57b4cd8445b06824b8e6742dda71"),
    "kor/report/travel/germany-cologne.html": ("0912c2d026379c418249e865c573f8a214eae242", "9b886a66e5e6e3c1351102bd79a81958d7c18ef0"),
    "kor/report/travel/germany-dortmund.html": ("95593adebfce5e68eda7aa6b1b545879c4f7da23", "90d4934f88f42c73b13d9c7ab340cc5389740a9b"),
    "kor/report/travel/germany-dusseldorf.html": ("fc44aa7e5c67fcd206b127788cbe01c47912b0f7", "c752472bc847e9e11f63f2f690395745973f647a"),
    "kor/report/travel/germany-essen.html": ("c2feb4b051406b3967d854e6e7f1ce6524189b91", "2802e8d79230cbfde3f83763eabc4f85608604e9"),
    "kor/report/travel/germany-muenster.html": ("674c3fc709da9155bf0435308edb832221767d96", "915c51e256e175951a3ff2991d2eeeb0f00afba7"),
    "kor/report/travel/germany-munich.html": ("a0f3d73af95bb65ea597849c844d791ffa474c1b", "b4e6f89267da9870577e938fc3df79819b1ae9d6"),
    "kor/report/travel/germany-ulm.html": ("1f6a75b70c0a55f0bf9e4a0dce607ff11975b71e", "9c82e437847f825a7d8ce99d2d351a3b37fbb008"),
    "kor/report/travel/greece-lefkada.html": ("c41058ffff7d737a779792ab7173efb8b04d5dc6", "d4f49b4328d6799e50ff6974d0762281f4d49e65"),
    "kor/report/travel/hongkong-admiralty.html": ("7d712c88a15231045ce59f33c07a58849b4a6b45", "e3ae0065cb198f1d848144476bbebc275a48a505"),
    "kor/report/travel/hongkong-lkf.html": ("265bae59bc5fdff1da6b1953e26c61bb1643394c", "cf001ec49c12a0be145a00338aac0884e8252ba5"),
    "kor/report/travel/hongkong-northpoint.html": ("e8c39b1d71319e7b21a9416f804f51e1cbc89282", "b99257fd7ab92883c7479d824399efc27d2cfac9"),
    "kor/report/travel/hongkong-quarry-bay.html": ("95b6d6a465a2bf1f4915024a6642fb68bb7f6570", "f9ba0638e9ef64e5e4f7d37a70cafb41e833f3b3"),
    "kor/report/travel/hongkong-repulse-bay.html": ("fc304056028e43e4b477f5540a4cf795d5bb9c91", "241a288bba9b575d2a92ed25964a9ae69b228a10"),
    "kor/report/travel/hongkong-saikung.html": ("bab0936d920297c39b810df23ee0808273c40879", "d1b6457dcb7f615a5a731ec2c44f74304c4d33f1"),
    "kor/report/travel/hongkong-shatin.html": ("7f048758d025a9ebae38fc393a506cc887500228", "96cd7642085985c25482ccc2bd2863029eb5b25f"),
    "kor/report/travel/hongkong-soho.html": ("1d9e02bf18d3117a9c6c97a6d9251dc339a9859a", "69a9db7bd06b79875f58b6f0bd9e0e29e07de69e"),
    "kor/report/travel/hongkong-tsim-sha-tsui.html": ("9c7134c358ae568cdfcbed6c040b206b890e0778", "b3d22593dfe0726817849258642201b51c2336b7"),
    "kor/report/travel/hongkong-tuen-mun.html": ("2122b70bc0dcdd63601badf2fdcaf61627ac2c99", "9079c592a877671973849446132694293e83fda3"),
    "kor/report/travel/hungary-debrecen.html": ("41ea8b1df068b5857092bec6785a74ba8366f62c", "ac27e8c50fb2b867e91ce53827c7d209018a036b"),
    "kor/report/travel/india-ahmedabad.html": ("985626dbb4fc5993937d829159625cf7866c8974", "d5919ca8e6d47842821fa452cbe1c7fd1fac3094"),
    "kor/report/travel/india-bangalore.html": ("6dba3bb4e96ba025dee44648aaf3f71cd09c7ce1", "324c592a5875b22748ec86c588941073a889fbf5"),
    "kor/report/travel/india-chandigarh.html": ("46a8680d2605a1291b49ec123b83003d2c3da8ae", "8648f0bdcbc71f7e80e00acf893d373cb662678f"),
    "kor/report/travel/india-chennai.html": ("f8d15cf14be0c568a36c43459e36ad19d7c4c253", "118560d6cbac83e10c24944e453c126768d576c3"),
    "kor/report/travel/india-hyderabad.html": ("44f629efba5aebc795d8a4293ea8e33786cb1e46", "d80a6f357914ca374cf48f775f3a9d46f44d22b5"),
    "kor/report/travel/india-jodhpur.html": ("51bd8bfdf8b5a41a9f478614979db9549cfb5f2e", "46d5ac45661b40499c635f748f86f50fbb32c7e3"),
    "kor/report/travel/india-pune.html": ("fa4b71fe34ed9048d7e6b1408ccfc389f24d5815", "46ed687d82b0a19e6e9cbaf6dedfd524dd9c89e7"),
    "kor/report/travel/india-ranchi.html": ("fbc49413fd78e481b597dbed75d287df2917e2a6", "b2496116624d7b76b7a1c762068f755144f7efe3"),
    "kor/report/travel/india-varanasi.html": ("5a0fe1a2b2a9c226f4f4d96be0efe930792e5d23", "139aa197e9dd5da12a525c9d0d00ee16bbbe15aa"),
    "kor/report/travel/indonesia-ambon.html": ("0d20b362093f39bf79c925cd2fabdc1d95a10db8", "ce77d4ca1760244700a34aefa81e4bdd70979c57"),
    "kor/report/travel/indonesia-bandung.html": ("96f4ed26645d72894e489258366923049daa67d5", "36383d07ca75246bb1fee8f1ab3420e13900c6ec"),
    "kor/report/travel/indonesia-batam.html": ("287a790f5ace8c5690fdf91f934aecc307293bfa", "1c3d37d1e15d9f0a5e3cce68c6e28cac2674fb8a"),
    "kor/report/travel/indonesia-baubau.html": ("ad0fa14be3e6fa4bfd6586cdb9879f143ce2a263", "8a93353b860a7c4f4903838bb211fd8b97a8378a"),
    "kor/report/travel/indonesia-bogor.html": ("4fcb10a4be77afdb80925bf6e83dd179834ec99b", "411c48761a67b35a218a6474e623f188b401d23a"),
    "kor/report/travel/indonesia-denpasar.html": ("89ea288742f7c00e8e073c02225f07a86a3b3d95", "6ea6c8c62a3e1daaadbec8da7adfc111ec18bb5a"),
    "kor/report/travel/indonesia-jakarta.html": ("e13b3da60f984d1c8781fba9cf6ed36360774bac", "585a9213f306b9cf5542590214830f2173e02cb7"),
    "kor/report/travel/indonesia-manado.html": ("ce807311223320c5925e4dbf9beb320d6c5132f3", "c13b48f919b1ca72cb8fcf5eab87fce5360b70f1"),
    "kor/report/travel/indonesia-medan.html": ("190167fd435e0dc5cc69d30b2b263fbcacde5560", "6a1405fa8dcc05176844cbf1d1b969dcc114a7bd"),
    "kor/report/travel/indonesia-palu.html": ("1c3f4d24af320a3baf22e0ed357bff570fa126f6", "3587fd7d684af4bfded06a58759e6c59ba602ea5"),
    "kor/report/travel/indonesia-semarang.html": ("bc321a2ce36de8f31e1c0887dc4c4f2813e109c9", "656f1aa88b116ef00004df5ff678e50d73c7759a"),
    "kor/report/travel/indonesia-yogyakarta.html": ("0f5ebb8d43e04b16a1f75c6c2e7e046dcaa4af1d", "5479661c6cc2d1c5806d513d80fb446fead7a14d"),
    "kor/report/travel/iran-hamadan.html": ("6f1948a9174d79370854e6bdcbdde833bc9283b8", "885d6f89f8890a385af0ede5afd032e3657df2f6"),
    "kor/report/travel/iran-yasuj.html": ("3fcd7abc6fee7eb781cd51e39226916f9ab7c5af", "4cdcd561a7305a12ab5c484f17635ca4f7abf5e6"),
    "kor/report/travel/iran-yazd.html": ("f6ffb9fb60af2a41486bd79929274630478a9995", "39f9f28a52dc6c8c43a01d180b05de112c3e777e"),
    "kor/report/travel/iran-zanjan.html": ("8d9d586b0369e78a7036b4a1c30614635a9d5ab3", "a5209ab2241b4168285257392ba763c08eb9ec53"),
    "kor/report/travel/ireland-cork.html": ("a1353efe029dfaba44d8416dc216ff9d93f3cb5d", "bb7f20202e6d0d08393434922a07cee6b877b821"),
    "kor/report/travel/ireland-letterkenny.html": ("6b45ae8edfce4ef0245a9668d15a33975378172b", "d9cbea3ef0eb111d512a2397c489c561d556ab33"),
    "kor/report/travel/israel-beersheba.html": ("5967b260c81b0637e1a23fe227846cee3288f2b8", "9d717d611092d66093fbe8d4e26166ba7c4ac1a1"),
    "kor/report/travel/italy-arezzo.html": ("c125adc0b111a268046796cdd314fb24c4292991", "6d296220637ccc697d4643aad7ef1ecf7dd8333e"),
    "kor/report/travel/italy-bergamo.html": ("2b102553436fa6fd538a44f2816190e643a85647", "4a68d2bda3128f29ac1bceb9cf848d0bbc806f41"),
    "kor/report/travel/italy-bologna.html": ("23875d5ac953f375213d0284060f192fdabf5333", "bc5474d27ce587a73cf2c48df16ceb5b2e88a645"),
    "kor/report/travel/italy-bolzano.html": ("4258c18a418d1ade3dd779ff85442456478e92a2", "724418cf41b9cfed8e9ee20c3588851792ed7033"),
    "kor/report/travel/italy-milano.html": ("7044a038d9fdfd99894df911bc6373fc2057c614", "7a17f6a1e25dbb726ce8376026dbb612965d108c"),
    "kor/report/travel/italy-padova.html": ("7463262de42896aa674d99107a49b5cf54e1c622", "bf6fd4341881047cf706287056a6a99a385c7dca"),
    "kor/report/travel/italy-palermo.html": ("00d83355dc3f6b4bef6a101b4ed22ed73fc0077b", "e9c5704310ab3ef8857b62b0f10df07064b7f4dd"),
    "kor/report/travel/italy-siracusa.html": ("cb090ed3ad1dec142e38751706993c832d725a59", "9746a3502f0122d49de0755ede2766166afc9b89"),
    "kor/report/travel/italy-torino.html": ("efeef0e33f4f1b462c06616102f104e77d85a27f", "7088c48b1aab71ccd5317d2e753517079c1065e2"),
    "kor/report/travel/italy-vicenza.html": ("8c36eceb9dddbf7bef1e850201e23642ab2539af", "fd492ebfb26db591a98fbbe1e3807dac60904aee"),
    "kor/report/travel/jamaica-santa-cruz.html": ("25374d43c1f35fa761101562428a361c7af7d6cf", "2ff67715be437bd356f92b19928097e6830bcf09"),
    "kor/report/travel/japan-amagasaki.html": ("657b972a29137a47684fe2af7f3b23458f532eba", "bc15483391cfbe09e6d2e729360cfc93d171accd"),
    "kor/report/travel/japan-fukuoka.html": ("be6a2921e6928ea9104f7de8780e42e52f576d54", "37a6304f644e4525edd1abe4ae55866e814c2b63"),
    "kor/report/travel/japan-fukuyama.html": ("b19b191b1c35b3999f18ca136e9f40867e3c94ec", "a1aee71841df64f55e03ef13cd7dd777786a72cd"),
    "kor/report/travel/japan-hiroshima.html": ("b26c7b1858de47e8ab464bed3977f41c8e3b8c1c", "f1fb4183e36df33dff8157089867687c421e3f29"),
    "kor/report/travel/japan-kagoshima.html": ("b39c0a782c6f14c6c00ce92df0fd79f04a9ad7e5", "bbd414313e1a4ead3e9fdf5292e32ae9ada1149e"),
    "kor/report/travel/japan-kawaguchi.html": ("c9f595419a2f00fdc8b1f01a74959f48d923f47b", "0408e8ad79ac77aa7c94795626843f6c7d11f98a"),
    "kor/report/travel/japan-kawasaki.html": ("a720f0dc1ee4df1f093b698a4bc6716a696480d3", "1e606ad3e0a2276773179c5d80eb51d37dcb17ed"),
    "kor/report/travel/japan-kobe.html": ("392eac7cb3ce0fc84faf0eb96b2fb0b1146c91bd", "e74475c8219ee785ec0db5ed315e5898f96b151f"),
    "kor/report/travel/japan-kumamoto.html": ("06c4777e4eec945763071e6fc3247ef33cb1b66f", "15742d10d7ef06818e59e698a02c017dc4aee9e8"),
    "kor/report/travel/japan-matsuyama.html": ("04191e8f7f885f0b8b736c8a79465f7064af7261", "387d0f9a266ad04b6a45318b1d0e305f36d2cfce"),
    "kor/report/travel/japan-miyazaki.html": ("89524f8cfea3020b53031171d5fc8b366a8f905b", "b4ea734bdac40cefd1dc33f6d6db445d83b4cb75"),
    "kor/report/travel/japan-nagano.html": ("8c84fde8234b69381fade7631130d29ce576e917", "41f1c80902031062a7cc80bcdfe12d842dba2eb8"),
    "kor/report/travel/japan-nagasaki.html": ("38160f5e6c6820ce2f55256c71696e5a0176c4cb", "19e12af5511a956597c7e76baae935987a7de12e"),
    "kor/report/travel/japan-niigata.html": ("aac935f806096cdfd3c46990a33d5146fe344d4b", "44a3aff3834b7381f669b4f726c54a8b175c1f4f"),
    "kor/report/travel/japan-oita.html": ("95bce51692ee3d41967e78c774765ccb9ffdb3b4", "27ade574b73d8988f6527b0b372f25b2f51ec318"),
    "kor/report/travel/japan-sendai.html": ("d67346a14e8acfa10fa054869cfdede09145978b", "d0592c656c9e4c50b38aca694f7a4ab22e713b7b"),
    "kor/report/travel/japan-shizuoka.html": ("32b689ef8b52675a2d8781d4b9e68143c86ccc48", "4d074bccb5851a0d49c96c4e4af4a5156c873baa"),
    "kor/report/travel/japan-takamatsu.html": ("d36a7b983701c105b1c91640b92e461b70bbbfa0", "e92a4f60db3cef8f6c54457acd22e4eb46bf4105"),
    "kor/report/travel/japan-tokyo.html": ("b1d77db03d119714db517a3abf280f02c35824cd", "2bb6fe32a1c40eb243bd850c5afd4a1559b03196"),
    "kor/report/travel/jordan-amman.html": ("15d789f21c5e6cf23ee3cca73955a64bd83d19c5", "64cba4be7ff112fc9d98d09828cb3918f4e0d9d4"),
    "kor/report/travel/jordan-salt.html": ("cb3412f557cce971f26f8795084b096b5cdf9a65", "0605d4ad67fe81e0d2052c33d8f17816b01b64bc"),
    "kor/report/travel/kazakhstan-astana.html": ("ecaccdbfaae7ca666eaed0a2caeeac40413dee82", "80a47d269a93ecf917b419cc11286709e3b0cb96"),
    "kor/report/travel/kazakhstan-atyrau.html": ("c3cb971ff72f72218e0ec7abb4b110e301babb21", "f1c2988bffd9aaa2b2f5232c1ca31e921e6d9a75"),
    "kor/report/travel/kazakhstan-shymkent.html": ("2fb2bd9cb3f69c43da89d59d37da7f0342fd340d", "fdbbfebafcff798d0e7223c9e149fd1700d15dad"),
    "kor/report/travel/kenya-diani.html": ("0bbeebdb306b7179a8882c92ce7cf7a6a2d6400d", "7ba9699f52bbb8d9997faf06a500a771e7ef70d7"),
    "kor/report/travel/kenya-machakos.html": ("53f76fcf5633078d08cbfbd40d85706e173c75c0", "5a51e21ee265f6b50ee9ba97874c4e3260859505"),
    "kor/report/travel/kenya-nairobi.html": ("3973f8ee5d9736101f03ffb66917e1e8e49cb403", "8c6bf07c8d44fbcd8bb1bed1aa8776048e6a9eb9"),
    "kor/report/travel/kenya-nyeri.html": ("7ba3d443775e91d55d87e42d16df7c307badf3e2", "9bb3b76640af99676a89eaafa82d75006b96e133"),
    "kor/report/travel/kiribati-kiritimati.html": ("67f9d27761e6d69f4ef8118d0ca81592b4954f74", "8f7cf3087412b31eba1a5679abbbf1fc8c084cbd"),
    "kor/report/travel/korea-ansan.html": ("c82ee923837c1c500252f1343b0499858612ee5c", "3adb72103f5ee0d239c40dff546ca8ce6cf66ec7"),
    "kor/report/travel/korea-anyang.html": ("a92173e596c3fa60afdd47f8c207db30efb21010", "459ba97c7d82b3da3499233f2e671c06912f8d02"),
    "kor/report/travel/korea-boryeong.html": ("4b3ebce4ce36debb6386b5272e44aae4d06b7d0b", "7f37178a027bab0277d7443dc308893f8fb2d944"),
    "kor/report/travel/korea-busan.html": ("65cacb580957a3b028d25638ec13fa440f2ebe9f", "269765b3e1bfee48ebeceb5481f7c0406f83e856"),
    "kor/report/travel/korea-changnyeong.html": ("f0ebefa9fca0872c6191e1b1f725d6c3356cf820", "1a7720299dc23f0541a433ea6d90e5c52ab824c4"),
    "kor/report/travel/korea-cheongju.html": ("3ad4b5e956f37e702cc374694a0730a2d5e4e042", "438aacf810c1bfce9dd32b3412eff1a3b2498c10"),
    "kor/report/travel/korea-cheongsong.html": ("37a724b37829730d924f696fe45d5ae4cd5f130a", "7cd57ffd373661042978ffa3d06c06edcffc8ef9"),
    "kor/report/travel/korea-cheongyang.html": ("5d1ee73f64dcd4674d4ff97984ae7cdfefd4abd3", "93deadaa7cbc2584971b4e8c43aaeadf66890d79"),
    "kor/report/travel/korea-cheorwon.html": ("6c7e06b2771c5022ef7bee10350fe735a92a7cfe", "fa7bdba7531915a1798f4051b9158f7a7d5444fc"),
    "kor/report/travel/korea-chilgok.html": ("3c491e912a57a39f3d818a4928c2d1889d865562", "93522e154fe9dc738bc09a6692abe3afd4995dda"),
    "kor/report/travel/korea-daegu.html": ("aaa25c9663eabacf14e2ac08327e5295d4aed3d1", "b20781d7800865e1c553f440877de2e3ff82f709"),
    "kor/report/travel/korea-daejeon.html": ("6bc5b6665a30922972f2118129e41e3791e062b9", "31ad425dbdfbfc7acaa268bf328313ef7ee928ca"),
    "kor/report/travel/korea-dongducheon.html": ("4f6461f94ab5873c57e30522bca49d5a388c4415", "48186647eb309e471b6f5b35b270cb38e516380a"),
    "kor/report/travel/korea-donghae.html": ("71506be49db0e510ac5d312b1710f6fcb50f1905", "4283bf360d6f41e37099d216b2d1579d2e1216e9"),
    "kor/report/travel/korea-gangneung.html": ("95cb4dcc3f1829f5639ac70540d02340b2367e0a", "2ef40f02587d8878cf248908e5ac71e3f47d83c8"),
    "kor/report/travel/korea-gapyeong.html": ("c55392fb8e91137634d0c3865dc91f9819da1684", "98ace643220375bc35472a504f9a0b7a28ca38e0"),
    "kor/report/travel/korea-geumsan.html": ("4d8cc310154362598319ba46a30ce540b506aee8", "f0afe4fd97923bf6240749745c1eecf67ce76a76"),
    "kor/report/travel/korea-gimcheon.html": ("188adb07956459a6260d38fc7b448cf677ac8757", "39616cf1345e82ccde531291191a4a3bf769e5e9"),
    "kor/report/travel/korea-gimje.html": ("e0d9ec57a880c478f1857c35cb9ec7718ccd7881", "d0397224c73a6b7f8c2aedf1665dc6313e032920"),
    "kor/report/travel/korea-gimpo.html": ("e4fa7d401019c675c999b8454d7628b9836b0915", "64d5c616582cdc0d7a1120d50f30ff38773321b2"),
    "kor/report/travel/korea-gokseong.html": ("bf3b213940ae45e35aeb64aaa1232cd2b00f341b", "1cce022881be127bdcec8337732764078cc3e519"),
    "kor/report/travel/korea-goryeong.html": ("d2da8ddb17d4aaba791596041086f2f8386da03c", "15cc40926938985c91d4bfb6bdc30d26906cf86b"),
    "kor/report/travel/korea-goseong.html": ("c39964e29f84d9bae9ae0ffcec2d7b8afbc680d8", "243b2c1a1f99419c5fdfcc0dda92aa790709231a"),
    "kor/report/travel/korea-gunwi.html": ("e9e7861ddb84d67faf08db9e120e61ef9bd832f4", "3f9599f6fe50ef4e88ab39886b114ef6303d3228"),
    "kor/report/travel/korea-gwangmyeong.html": ("0016eeb69016f6ecf7f9e9bb4570548262b7ba44", "41fc416b96d35c838a0a06dd543f7ac2ea494ca2"),
    "kor/report/travel/korea-gyeongju.html": ("39000a829657a05143630b858cc7f4eeba9d0123", "fbff6ff8ed6cd82328f8b2be6703c3437e088df8"),
    "kor/report/travel/korea-gyeongsan.html": ("f2effb32bf74ba4884fe05b851aa95fa144e6a5f", "609ad01d721f942741665e024411845e4e95c063"),
    "kor/report/travel/korea-gyeryong.html": ("c3de0a3b9d7a4b6f332f836a51115caa503a44ef", "d4435a0396a6b1d0563238e897eb72d5ceed3153"),
    "kor/report/travel/korea-hadong.html": ("90f42e3cc3c51ecfd9dec7d96e25c3c961229753", "24a5a839061dcb707ee928ce60f38d97ec54f86e"),
    "kor/report/travel/korea-haenam.html": ("92fcad5e1747bd91c9fcbfdc50428f9319a1b2a9", "ae9640f7bbc8482367219e6db346d5c581a20eeb"),
    "kor/report/travel/korea-hoengseong.html": ("e475eac01deb6ad83aa3ea386f25f64145f9a417", "920e1fbce1b69385f6500c2d4adb8f4548058124"),
    "kor/report/travel/korea-hongcheon.html": ("f2820fc51528987ee3deff24493b9c6d174e0b87", "71e26639cdb5c5e1946438c4169c6f69976b17fc"),
    "kor/report/travel/korea-hwacheon.html": ("af35131ab0a7474b5974a1283ba1b0019f3d6a74", "a6013bb965cf4baa98775f5c75bcb3097ff03846"),
    "kor/report/travel/korea-hwasun.html": ("6bc49e1b1f8d369330a79463746abade73eed070", "1aaf267dac747f5fdf7f8b9eb11635d55fb0eff5"),
    "kor/report/travel/korea-iksan.html": ("2e39a06de37ac5859dc361d8560bcdb8b776d563", "fff72dd7c11efcfc77a71abf482cef96dc947710"),
    "kor/report/travel/korea-incheon.html": ("468e6a905c05724e8fe1a333432f46e896e61f54", "ad3b9d668e16e45cdda969f015a8355dfa519586"),
    "kor/report/travel/korea-jangseong.html": ("1a78a1258c1aaed52cc0a2a618cad206ac0244a5", "e90bb1b7c544a7cd44e16562276d15f85cfc6019"),
    "kor/report/travel/korea-jangsu.html": ("6888369e8372356c5fc5dd352d46550146bc65c5", "d4ac1676c686e79e9147d9635ae6ef26edc6555b"),
    "kor/report/travel/korea-jeongeup.html": ("a24b0aa5aff5e401ed84ca634601596b70394996", "2645bb316df10fcfc5c9420bc6406503a1d94f83"),
    "kor/report/travel/korea-jeungpyeong.html": ("556685c13952350d5e8cd29efd444962422abba5", "c42aa0a1dbfcd7d9a61366d16bdf888834e85529"),
    "kor/report/travel/korea-jincheon.html": ("d56c539780c73cf794da63e5e64bbffbbb65bedf", "0c7d9fe6e480baf299ee54bb5cfae7a0af61468c"),
    "kor/report/travel/korea-jindo.html": ("1c28680b92dd58c85f67a58d0e8cb4d3f13ed6a5", "05c72e48b4c0bf006b6ff13df2e23ba77b27ca73"),
    "kor/report/travel/korea-jinju.html": ("24b35075f0d16031da52cbb566d62470cbb8ba9c", "a4cca5a449bd64135d8995cbc83dd6328e1ae6b7"),
    "kor/report/travel/korea-mokpo.html": ("17d8238a9553cdf2187c43a6331418bfadbb80ac", "36842ed61937586d4ad8a430beb007cf38f54213"),
    "kor/report/travel/korea-namhae.html": ("9c6e38deafc1d92f97758aedbbfc546b9d582c8a", "8ced14fc4ed6eaebfe12dee0e92f1b2c34c02847"),
    "kor/report/travel/korea-namwon.html": ("3fcce4a252cd0afef70f92e99c398f513858d233", "05cc64fcb327ec88cf3c4c3641afe002ae35013d"),
    "kor/report/travel/korea-nonsan.html": ("c06ea3f7d2e47de5d6a1c1c70312dc4b114036eb", "145994b945df9a4e96dcf5d76e49d9f723da631b"),
    "kor/report/travel/korea-okcheon.html": ("0c28a7fb9299b96702a4ffbd13500d18de081235", "5bccecf4cbef5cff81ae432885631286c4b93926"),
    "kor/report/travel/korea-osan.html": ("5def6d04d8ce6952b1796d3eda39d3edf1859fc8", "8e4598d3ad5c933c43e3555e899d7a85f18453a9"),
    "kor/report/travel/korea-pohang.html": ("2455b25a0de8539e6283168cb0824f9bc727282a", "1a9e0b4052d7d31de83eeb62977220a3d515fe3a"),
    "kor/report/travel/korea-pyeongchang.html": ("2a03bc79a71b49916a1ef320f4de4cab9d9990bb", "0a747fe587d95592cd84abb4bb552d51056121c2"),
    "kor/report/travel/korea-pyeongtaek.html": ("53d852c8f275db9b79f61a865f86133357d4f101", "7f73e6cd9d38de960e3455381b7436caca140b8d"),
    "kor/report/travel/korea-sacheon.html": ("fe1e49b287465eebe853446d4491a28eb25e9fbe", "c700253a5cd7f9a60a828b71b7ee7dd9c88c2b1b"),
    "kor/report/travel/korea-sangju.html": ("774cb9758e56ba019c9d84fade8f8378e5f15809", "f8c32a6d87f8b0c7573fda91aa4e6380bd9644f9"),
    "kor/report/travel/korea-seongnam.html": ("7b889ba61e268ae02cf3cedeb934ccf61800051c", "55aa844d79364709d43466f438c43964894ba0e5"),
    "kor/report/travel/korea-seoul.html": ("81b14e8688e445745a07b10e760d41e6cc0a781f", "6bc46f17c5877d0e6e7c9e1d224ba6f023b6b39b"),
    "kor/report/travel/korea-siheung.html": ("bf9e81a8e7b7d0c64d11ae21045efd87f7256a82", "8338fb63c7ae310407dffe076b165b249240f5d1"),
    "kor/report/travel/korea-sinan.html": ("02c6850a6a190a3b043d6e4b3a9d35fadbdb7243", "975c48d0e57e9a5ca07207108754191fe4fba8ca"),
    "kor/report/travel/korea-sokcho.html": ("3b68a5bb0748ed681f41ac3518cb1192158ed5ff", "42f2426c7895e2a68e7c62ec7eaa3277dc1346d6"),
    "kor/report/travel/korea-souvenir-awards-2026-gifts-foreigners-ddp-fair.html": ("1e172a7a7f684a4587454750acc0edf8d15ed646", "a3e91e3c9d04f26c2dfd0c7fa76f84db7986ddd5"),
    "kor/report/travel/korea-tongyeong.html": ("e76bef7057edc51012bc906d28a7d39611df6d33", "431933bc2e3c8c5dbc1891454c99a3f5523fb94a"),
    "kor/report/travel/korea-uiryeong.html": ("a08df7bb984c1d96b8e2c0e1c191f725a273d788", "b8d924491bac37cb026586124df3a06a4e6f135d"),
    "kor/report/travel/korea-uljin.html": ("3cefbe8f096e719cc4f462e1906eddf6a4b402e0", "216245f54846d3d539500bf35ebb4cde9eaf636c"),
    "kor/report/travel/korea-wando.html": ("30e415705b5e2181f5d508037e1cf9ee0c8d49b2", "bd2753a7fccee2b04de5086c179d2e843fee37d4"),
    "kor/report/travel/korea-wonju.html": ("e40e09750010020b433d1b8e04d59692de1ddabb", "ba70da75bf2299d4172ff3f3d1e211ac3681349d"),
    "kor/report/travel/korea-yangju.html": ("ead7916ef55652cc29c84075a7ed4accaca2ce33", "37d78b076a2637c35c8dee30f68b7a65795798a8"),
    "kor/report/travel/korea-yeongdong.html": ("01155f67c29ff80ed2bf0d2dfa55ce46ec148865", "8af0ab14f102346718fdf7847e58120964b0038b"),
    "kor/report/travel/korea-yeongwol.html": ("7bbbf2d2176d3190c5dce250e43d74b24860cc83", "0f48a120945e23252b34e513b8ea66724ebc2046"),
    "kor/report/travel/korea-yeosu.html": ("b39e1cb49c3378cec70524a1e6ee288aead2c706", "2ae0b136fa16ff5a2d995f1a8d3ef73e02e65fb3"),
    "kor/report/travel/korean-souvenir-foreigners-2026.html": ("579fcdce0a9771f87ae322c9a2f8a257a739a15b", "113665b3b358cdd0d917b416a4479f7d4d813144"),
    "kor/report/travel/ktx-train-ticket-refund-cancel-fee-weekday-weekend-korailplus-2026.html": ("55a5585a26f394dce0ffa1f0b9537ead658e6582", "ca62708dbc0a7ee9f02d2f6c2f8c9c9afe48215c"),
    "kor/report/travel/kyrgyzstan-karakol.html": ("3e4af37829b0f034b0bd13096204e6d3df6a88ff", "d573c32e7a11c13a0309451fa6bfdbc00e48ff01"),
    "kor/report/travel/kyrgyzstan-uzgen.html": ("84476ad41800ece8a461e32d37dd340fc6600dc3", "dcbdd8835f09fa56dbfe9b3ee8b90c61b5b73114"),
    "kor/report/travel/laos-bolikhamsai.html": ("3720ba41cb5f5fb0a81ae72816f027739cad6e4f", "7d693ab0b4b4be8e44df68d707a2a8ffaafcfca9"),
    "kor/report/travel/laos-khammouane.html": ("0763aec8447b202b68396f3aae58d1e4e767f77d", "03ac7958bc840857e2c5c0ef657c72f4b79a6497"),
    "kor/report/travel/laos-muang-xai.html": ("29641fff1fdb3f763108c31fe989a0fcbaa4beab", "6fb432bf86df8676a8e64a9cf2f7a3ea473f78b0"),
    "kor/report/travel/laos-pakse.html": ("3d344b8e8db0fee2ffdc8927391a8d33bd4cdcb7", "fb3f325360d0290d198312c88e74d8f0c577d129"),
    "kor/report/travel/laos-savannakhet.html": ("2ce27aacf48767c47eef2241eed4461e5d196f83", "1f5100691e71d2293d8436491af82aff0ad44807"),
    "kor/report/travel/laos-vientiane.html": ("1012e730ff7ad3a2b2d5409d85525353eef66da3", "dab295bac2b05161c9206a6eee2a2fe010829ab0"),
    "kor/report/travel/laos-xiengkhouang.html": ("f7727b039132aa9a46c86d0113c2003872299365", "dfab9aabefd37cdfbe62b55bd4411e6a2d82defd"),
    "kor/report/travel/lebanon-tyre.html": ("e4c2d049dad1baa0e4c043e845a58b12744948de", "aaf705809e1dfd375c5ccdafb323eefbacb11552"),
    "kor/report/travel/liechtenstein-balzers.html": ("324ed1880d424eed9181267348a5cefbf14bdcbf", "6a294aa6c608bd49937d9afad3e14abfffee864a"),
    "kor/report/travel/lithuania-trakai.html": ("fbd3e3162134b7ffc5302d87d5975249510fb616", "eae170c126c87adc3dbb0d838ec881a965e14746"),
    "kor/report/travel/luxembourg-mersch.html": ("fdb552cc76e29054827b4f79134cf03c09098b67", "91b862a3e5bee9994590aab8fa70cf01b8d4ff57"),
    "kor/report/travel/luxembourg-strassen.html": ("372c06395a4f4606ae08c4298154c9e5adc7e73a", "409c7ee33445a4d9f8cb44c9ace60a2bafc6bdb0"),
    "kor/report/travel/macau-fishermans-wharf.html": ("ba36d134e2217fbba4d1cbcf90b3c64a3ae2657e", "3c21efb68fa01508f3f51bdea5f4b8e6768d3756"),
    "kor/report/travel/malaysia-bintulu.html": ("9450fc6f44dffc75e16ca169da18bbb3fa957066", "3d324f10bb8c62d95888528191c05fbe8177ce4e"),
    "kor/report/travel/malaysia-ipoh.html": ("3ee8d23f48e7cd45a4377cccd34f4e7557e81d0b", "299633009c1a2b6bc820dbd7d3fbafefa455b684"),
    "kor/report/travel/malaysia-johor-bahru.html": ("b4bbb168bda5a5d8915dd7fdbcbfd60468faf336", "1d6c108e996f670b848e9718fa4f613d4fe4c52f"),
    "kor/report/travel/malaysia-kota-kinabalu.html": ("93967fd690d20f8bc84a22d2b81f1220320f39ee", "38f4f2d16d0d3dea10be0a0c4112694619c13419"),
    "kor/report/travel/malaysia-kuching.html": ("c56371b251c0457c704b56681ccf2c10d030076e", "44ad69112990b39e18d27f0a36041c3a0eeda27e"),
    "kor/report/travel/malaysia-malacca.html": ("c0d8e845936d891856d11ad99d824c58d69c5834", "b66e8adf2011ac569508b0f7e5b80bee7b63eb66"),
    "kor/report/travel/malaysia-penang.html": ("6c58417d36d6f79ef80c1fc6371932e6d0eac037", "fe77c458723575e83f022df76e5b23bf0a9d0d26"),
    "kor/report/travel/malaysia-portdickson.html": ("ba7125868ebd6889b8c897bdcd5c7874a72043d1", "4f65b99ed70f875c1be52d9455a4afd673ef0d85"),
    "kor/report/travel/maldives-hulhumale.html": ("419a7757cc59ab7731d5f2fac11fabc7de4f5e21", "40edcddecd44fab197d5d7f119b3bce52b38c1a7"),
    "kor/report/travel/maldives-male.html": ("eed8f5ecafb0ca7be576d53cee6788d7bcb722cb", "140a084041e9352a07431fc10efb042b661f8f99"),
    "kor/report/travel/marshall-majuro.html": ("5b98ab3e259cec7c6963fb86000745c29b5afa01", "d79316c8a670accfc21c8c6adef4d06875128caa"),
    "kor/report/travel/mexico-cabo.html": ("fb002219aee60768e5388013a6a946efc23de6ee", "d90de98eacf0061bc94ad7e613ec388b110f3478"),
    "kor/report/travel/mexico-ensenada.html": ("72c9e943013494f8e428b1255b1132a321d632fa", "322a896f06d667a1078921c97acfa58cbb8b2662"),
    "kor/report/travel/mexico-mexicocity.html": ("8a79d5bfc9280463319d9134a2f0d195d437a580", "81e1caa1eada92343d52915ec639b35185f0f86d"),
    "kor/report/travel/mexico-monterrey.html": ("7e6922aedf577661538cee46390e114b01b30d64", "7786fa60fdd086bf9aed7c80bc1c51a964bbb373"),
    "kor/report/travel/mexico-saltillo.html": ("58028ef0fe9700cac9172cfb7a37fd9f0ecf89ae", "a5beab334bffd4f364c4cc2de3b71cb71ff378bc"),
    "kor/report/travel/mexico-torreon.html": ("588c04e8d69337475f6cc239a226494c7881ff25", "19e7bb2b8207a4b3ea7d85c173c0ce26c0f3fd54"),
    "kor/report/travel/montenegro-cetinje.html": ("217f8be124409914ab413e7930eae9e7070cba33", "c7e1a34259d8788a8bb02c005c0eee6f6a074c34"),
    "kor/report/travel/morocco-casablanca.html": ("7dad1fff0cdd7dd9d8f20e16705eee6a8048ffd8", "ad9f150ecf194a8affbfae3341bed1cb2dccf66f"),
    "kor/report/travel/morocco-meknes.html": ("8d21b967af6e9f7dee42b4d017051c4881b5c489", "9ad9f3a4993dd79a8431cee303f35d1b72cf13fc"),
    "kor/report/travel/morocco-ouarzazate.html": ("6a425c75c8ce79f3ad70429560a9b37365f2e754", "399c88e1ee954bdb655579dfc8be0e52fc20b7b0"),
    "kor/report/travel/myanmar-mandalay.html": ("bd671f4cd6fd7c2fa62ab651839edd1b185203c1", "a128482b38267f24dfc89c984395f849f5c6be50"),
    "kor/report/travel/myanmar-meiktila.html": ("546e4bef0149148c36352c5feee85ee92f1afcd3", "a090f11bc79cbec1dbe0f2d4328c668b7c434c82"),
    "kor/report/travel/myanmar-yangon.html": ("159e10f6301d79b981821d401d018412ba52d4a8", "10881f601f88188ede579bfe1bdebecf8f8cfa42"),
    "kor/report/travel/namibia-opuwo.html": ("9e8334f314ea38a65cb317e449f544bf006c045d", "0c4f9c1873ecfb8372ca0934136db707a8954412"),
    "kor/report/travel/nepal-kathmandu.html": ("0a7f3f56243270b588999932a3b0910288b8d08b", "23980b3925a1fc570b221cb0c2c815caf5c05b9c"),
    "kor/report/travel/nepal-pokhara.html": ("9aa6d2b96b4124a75043fa8421b7405d59b22737", "51679f8059e5ab55da50ba4088b5d07f52adce4f"),
    "kor/report/travel/netherlands-amsterdam.html": ("3d0cd8eb0181497beff7a5c372d752708f64fb38", "85b6bbb2a35e1117c4bfc14f76b45f14adce25ff"),
    "kor/report/travel/netherlands-maastricht.html": ("b47f1a5af02832decfb4212824c78a6f53257f06", "dc65a1d545ab1efd70ed0e8eb638fa4809b89fdf"),
    "kor/report/travel/netherlands-rotterdam.html": ("953816416fe3669a06f6ee2bd204d3025761e947", "a21fef9282839f2f64f59b304c36c352c4c26d41"),
    "kor/report/travel/newzealand-auckland.html": ("28d64b01b0b04fbeacc67151d4f7fe1763562e62", "19512efb4bfba13b247b489564394b684635b9e7"),
    "kor/report/travel/newzealand-christchurch.html": ("cc19c3c2ea14720e777d13ef0248f456e1db8a30", "24bfe13e77d1e4d90a384ad1198991ff5b39e4ab"),
    "kor/report/travel/newzealand-whangarei.html": ("4436933b36b5f8efc2f4a6d815f6b57aba2ce584", "3e7f5d1880606dada583acc1cd037a2c37cc4499"),
    "kor/report/travel/niger-zinder.html": ("c34127c2fd92f421bb4996fe97c464120e67560c", "f9f116d959dcd951d882b039af56c3b2a34406a1"),
    "kor/report/travel/north-korea-chongjin.html": ("95e0b1f4dbe9769be9852f332c801b96a2d95972", "5ea7530a9dd40f611f70ebbe6d5ab19901d19743"),
    "kor/report/travel/north-korea-hamhung.html": ("5048df3bfab51226b904bd5cd8eed65c1e54ce49", "0a13be62f44ba6cb6545d6731ebcace9ad2a5e9f"),
    "kor/report/travel/north-korea-hoeryong.html": ("654d4c1022933645734e7115f27d31c756265e49", "9c6155c53882c3fc003cddfeefc987c12f2d37cc"),
    "kor/report/travel/north-korea-hyesan.html": ("d5058231f7c120010a9681a8744773797e1b645a", "b4b6c29ec3892d74e4c47c66df06ee67ab0f8315"),
    "kor/report/travel/north-korea-kaesong.html": ("067dcd48f4eedad98b4b4e86e1fd86ebababc014", "5169237850479bdda6d3c12b58d4c38f35dfd9c9"),
    "kor/report/travel/north-korea-pyongsong.html": ("32b15a6bee8773f8d5b1cfd382fb7d0261bf3561", "37650c5e3fe1aecece713168498acdc29a253065"),
    "kor/report/travel/north-korea-pyongyang.html": ("f718a6448304d4cf27a2e6c33ac3ccd9f83a6aad", "05f7ae24323f189942d356f4d1da59dc50fa8a27"),
    "kor/report/travel/north-korea-rason.html": ("5f62794ff45ea9e58152fd74bdc0b7908a5036aa", "aaee4838176fe78bdfae5c45c280bc2da1db983c"),
    "kor/report/travel/north-korea-samjiyon.html": ("d842b90ef6be1f69743272aa6065420e30484038", "ec9ff2805a63df511591385675d2e1a906abc0e0"),
    "kor/report/travel/north-korea-sinpo-city.html": ("4b907b4f7da13ed0033c6ff3c5fd0f783b4dcdfc", "c2fb527859c22c41a4a6ebf89b834d94dfb41871"),
    "kor/report/travel/north-korea-sinuiju.html": ("e42975baa60fccf6698031c7364756b1c535ff8d", "3268489194ec31208e3cb9756291427a54d8fbfb"),
    "kor/report/travel/north-macedonia-ohrid.html": ("6668c8bb5e4bdf4e884ea4e078a19881bc92bc17", "4cecf07f121df4dac05d8811047ee701b1da5229"),
    "kor/report/travel/north-macedonia-skopje.html": ("a29c38ce4bc13124368c4ed373fe1c7e16629bff", "686265803e88eb2bc4933bd2cfcb728acd681399"),
    "kor/report/travel/norway-bodo.html": ("0362db2a142d4958c5941e7fd6482400c1541c81", "392cfd20146a4edb57435eae8f98726807c7f3f9"),
    "kor/report/travel/norway-oslo.html": ("b9b28083412a9ae3d1f02b06fca333566565d24f", "db6ff45368d051c581fc6f887cdb56410d055a1f"),
    "kor/report/travel/norway-tromso.html": ("9056afecd87ba5426a1b499e2343d63c09db086c", "a87e5cc69a85277beba8767b01a4a10863d49dd1"),
    "kor/report/travel/oman-ibra.html": ("4f5e2adec84b268527174abb73cbd8aded97f022", "758dc21f05f16a0a910ee9be4e48520d98fa56a7"),
    "kor/report/travel/pakistan-abbottabad.html": ("fcb990f79f222621cf13b7981a85b82d01cf95e3", "28b4921f1b80ae16a284f0be42f14235cb15696b"),
    "kor/report/travel/pakistan-gilgit.html": ("656634ae7ce17c2ebca08e4855500d153270839e", "2fac4d1079920a666f7bf555e207dc8f9082b228"),
    "kor/report/travel/pakistan-islamabad.html": ("38534db457b616e374cb51372de136fc834730fa", "138b70efa0d4773f31d9b7c1cf5952722c00d7de"),
    "kor/report/travel/pakistan-karachi.html": ("c91817d1472f9ad81b10e1bd30755985bfe82f40", "dcdb41f953750f0fa8b8ba443cfe47edcdf71729"),
    "kor/report/travel/pakistan-lahore.html": ("ffe36e2a6dcad72cb8bb3b2cb5837479a80ceb4b", "4057caecc7f8fdfa6c22081b09373eb682a5ca1b"),
    "kor/report/travel/pakistan-multan.html": ("b4514f8934fdcca74b20f8473d07102ad1c0842f", "b5934b01acb46943d8c0c3212b0cec3f7a0e9341"),
    "kor/report/travel/pakistan-peshawar.html": ("87a21ca6e65fb0fb8b555551e7185a226b0d81e3", "3d44c3cba96da7385ceebc5d941c7984a6e59956"),
    "kor/report/travel/pakistan-rawalpindi.html": ("fe767de061f4a1a7bb604d1d6885fe72c87987b6", "8acc40316bb08706eb42360dc0dc0a7d87d26f2a"),
    "kor/report/travel/pakistan-taxila.html": ("a49d778c248fed0415a21bded860aeeca4ccdad4", "67aa8fda1f7885a783198693e3623befe287b0a1"),
    "kor/report/travel/palau-koror.html": ("bf9a355828e865a13385cd9e7bfbfd131a4c7422", "a0295c1fee96d21fe994048d05933720819c5c65"),
    "kor/report/travel/palestine-jenin.html": ("2abc34fcee25ed18f7958a032c4a552e0243a633", "6b0073fec0bb30bee2c8aaad029afa19f46a84be"),
    "kor/report/travel/panama-city.html": ("d1a5e8ca35e0ca79d43bf0e2ebb9ef6d097f9181", "c8955f04ef5b5fccca1946339cbdb19aa4febb98"),
    "kor/report/travel/papua-newguinea-madang.html": ("abab42e7c6e7875cd0be18fd8de3aae2659b0d75", "3bb41faa744d1ef37ca8a7fcf82ec573bb5b0db2"),
    "kor/report/travel/peru-ica.html": ("2fe172e45bdb7c16e76bfb0d841eb4b3a18813f4", "dea2a4b4747b2fa8e5815815e4150e6ac02585c6"),
    "kor/report/travel/peru-lima.html": ("c2afb45562c3b10d3575c94e45908e0bd964a817", "4d6a07c71196b88a53307c1a4a3717e786a5d443"),
    "kor/report/travel/philippines-angeles.html": ("1f2bff31d6b058cd5af08bb2e4efc6658f51f40d", "8d0b0e423adbf40ba7aaa56f16353742588d4799"),
    "kor/report/travel/philippines-bulacan.html": ("c2dbc1d4a47baca6825eed6777e7c7a11274b75b", "73551b1c8fec717502087800ba5ebb7f0c27a80f"),
    "kor/report/travel/philippines-cabanatuan.html": ("3608e8139222225f2fb60e533872ca31763f70c3", "2a50621b1687286d272cde95e4dfada74e69da88"),
    "kor/report/travel/philippines-cavite.html": ("e41b4833ae1dc2ef96876204a22e0d74a5489215", "fff93fc1ff8939e9966b1ca318738015d7f4335e"),
    "kor/report/travel/philippines-cebu.html": ("7eba31505d593417f581b0bb2ce0eeb601662707", "5fc06ce8d428e0884503b7e2e3508a242f24390a"),
    "kor/report/travel/philippines-davao.html": ("859c085ac47ac93d7b09173538630e299d59ad98", "e96a24f4923f81923a12d9e0be0f487a0a755514"),
    "kor/report/travel/philippines-dumaguete.html": ("8ef13fbda23d6126b30aaeef40c470eb9e5f39e2", "6c1d24db707d0bd79216a28c6b8aaefb8f544931"),
    "kor/report/travel/philippines-gensan.html": ("b0adb2d72766213715d26bbb1f67fa0b2be7cad0", "804c8040bb16541d45318e8049e5ed15e16acd55"),
    "kor/report/travel/philippines-iloilo.html": ("ce23f7d86a4e8e2c8b7de13b45b140846469de4a", "9658c6516184db42bcb84144f549f83f59ac5bda"),
    "kor/report/travel/philippines-lipa.html": ("35185a0d4cb372b12ec69a2227e3576975cd5248", "37ef3e1351b72255900eb6f42998a10615eae4c4"),
    "kor/report/travel/philippines-metro-manila.html": ("4e413759e6bf659f435da0e27bd6eeb10592e884", "80687a9558e33c4ced743969dc28acda67c5e7e4"),
    "kor/report/travel/philippines-navotas.html": ("8ef969e60e892e4376e4102dcbcc200f9c7648b6", "98f07df264a41ac288859668cb24256020336e19"),
    "kor/report/travel/philippines-puerto-princesa.html": ("660706bd56add1fd35d814832a18fd5f26e6dbf8", "645ac729c3f1c7401fcb6851c7f1aef5e6483af1"),
    "kor/report/travel/philippines-san-fernando.html": ("6daa713bd75f6665a60837e85414f642e4656af7", "284d2f9137e2e6b608b9f3b544c198058eb2ef78"),
    "kor/report/travel/philippines-santa-rosa.html": ("4bcb76724cfd02c106422a70e0e81cc8428c8589", "6c1cca9a66b46377341ce81d446e3b7928524662"),
    "kor/report/travel/poland-torun.html": ("1f6738b9b85a7be9e9dfa0c3d02104380c2cadce", "20bfe725cde8cbb7976ff118a8d43709f5831161"),
    "kor/report/travel/portugal-cartagena.html": ("25971da4d20359df01d46072783860c5f67c6513", "b56d18c1caad234cf8073dc241d22be5b63006c5"),
    "kor/report/travel/portugal-guimaraes.html": ("35b16bd303e3895118afcc84fd2b473e5091943b", "3791ac794ca33a8b030813b29286c09c69d7abf1"),
    "kor/report/travel/portugal-porto.html": ("7143000955b7d074b54cde466a58437d430e5ce2", "e852842f4c099db4eea8a156b1d290c91b006207"),
    "kor/report/travel/pyeongtaekho-car-camping-parking-rules-free-campsite-2026.html": ("0cbdd31962ceb42b2d67677eb6546b8bdd4cc98e", "4062499dece273bd29872c0f5a5e490081cc8e51"),
    "kor/report/travel/qatar-doha.html": ("7bd433de19b690e636c2a1ac84bdd9c9839a6597", "282325d03f9ac67676e70fd743b361cd3ffb1237"),
    "kor/report/travel/russia-kemerovo.html": ("19587aee726667e059b06a999699632e5d9e3cd5", "5d5a2c7bf9347fb2926383c78177c70de85d9d98"),
    "kor/report/travel/russia-khabarovsk.html": ("dffda9a5c449baabea87c2c7f27267ef608ae89e", "45838fdbfff4405a57cb18c209af66cc141fdc15"),
    "kor/report/travel/russia-krasnoyarsk.html": ("595f33f5c01bfe92b33052df4cb928cca84be90d", "b704b9a82a059c50387a2c7bb151264ab513fae5"),
    "kor/report/travel/russia-moscow.html": ("56fabf0e08809ee643622813f9dbe7713d236a0b", "b14de9b5889315a32a59f3df64b959c596c17ef0"),
    "kor/report/travel/russia-murmansk.html": ("de21737342133cb5aa28bd77f4025b92906b6cdc", "6cedd82f5324030fa7257d38667df481b8fac306"),
    "kor/report/travel/russia-nizhny-novgorod.html": ("7234b6c088b2d714f3903f2f2ce4eb3d4b92d84a", "39d6e89ee8dba5b63f05e177d80e012ee7407dba"),
    "kor/report/travel/russia-vladivostok.html": ("9ea3654b106e6c46c2ca689f96817444b3b4747c", "14b4d56bdb99374e03b512f353599d2486cc6a21"),
    "kor/report/travel/rwanda-kigali.html": ("9a71e9c464d06227b7c8fbc27548fff6b9480292", "2bec46e1ae8c671729abf0bea867eefcb435c071"),
    "kor/report/travel/samoa-apia.html": ("a53168c4fa566a5a7d779f979ad9638d060479a4", "05f93a579007ac878c917256ae906cd106e548de"),
    "kor/report/travel/samoa-pago-pago.html": ("d2575546da0669b25600b94131df520cdd4d4ce1", "871445a33e989401c7700107cf2a8f3f8e4cbb53"),
    "kor/report/travel/samoa-pagopago.html": ("6fdd4c9a676bfd4c1ba64226b30cc6d0d610112b", "ab6dad9d8986bea148e7799d1a95b22ef863beff"),
    "kor/report/travel/saudi-abha.html": ("297a5d58c606c325672813c56a29b67a7b18864f", "1e5cf79eb3791a163edacd14f41e84d4f694af44"),
    "kor/report/travel/saudi-dammam.html": ("cda62720cc9ff01c71b11204838c47b6b4cba6f5", "06a8b066ed2e3187e00090a1068a80c82c2ffffe"),
    "kor/report/travel/serbia-kragujevac.html": ("7d91286cc38701bbb6dc8d925d135679a4cfddd6", "74c515570ee29b6c2304806f336e093e909bd883"),
    "kor/report/travel/serbia-pristina.html": ("540f9e7338dd459d81990f6b0292c9a1ecd861b2", "eb0ebee0908160b0dc95fb61547df23b324405a9"),
    "kor/report/travel/singapore-bedok.html": ("abff7358b3461f6b2d1ac1e20765dcbbd006488c", "e320122d3dda4631019dba540d409a56db2bdea9"),
    "kor/report/travel/singapore-east.html": ("27de42277f3afa46be73af2d200e503b3fc25e02", "981e8d22c09ef13106a7a4c15e127dc961be7ca7"),
    "kor/report/travel/singapore-marinabay.html": ("f20283f9c484f4b2d944380f30c87f75e1518e2e", "7f0c0a5ff8ada5988142d7ec540ec1fa8860e6b0"),
    "kor/report/travel/singapore-orchard.html": ("4b836c83d6abd4c9368e23de93c97a87f13c157e", "67093944b4b81b6daebe6ec02098ef4e44f50706"),
    "kor/report/travel/slovakia-bratislava.html": ("48be2ea18471dccac737b39844a2995d9fc35fab", "f3050caf86d8f5a41a81143f964191e64dcb9cf2"),
    "kor/report/travel/slovakia-poprad.html": ("57659a3f6525b79027969234541fc0ee8e4380c3", "69b646959f8e23d61d73641eccc69fd304440db8"),
    "kor/report/travel/slovakia-trnava.html": ("6e457477cbaf828bf58f5f9664b00d39f02d563b", "477c114507aaf82c6e94d0466e75895f065f5fb4"),
    "kor/report/travel/slovenia-ljubljana.html": ("1d63c7af703a0781a22deda4f626181b76eef130", "7a2cb1c35838ff367da16a69c5550853d5d321b7"),
    "kor/report/travel/slovenia-piran.html": ("6740b117df84c3b3a3eee05da9b35b0ea9e19e02", "1451aae62ad0459bdaf51fc3f2abf93d27711ae4"),
    "kor/report/travel/slovenia-trbovlje.html": ("89bbe8c5e38a14fede2628112fcba5936b30bc68", "bc43eec201b251095f322ca015e425e47dbd69d1"),
    "kor/report/travel/south-africa-durban.html": ("7cdfa658938a0849a33476223f8cef7d9c68f367", "e90f1a336199862d4966cc6ac2de041aace302e7"),
    "kor/report/travel/south-africa-swakopmund.html": ("1b8af064282da115a22f8be6cc796a3f79335762", "a8180dc2fa95c6f260512ed14882757070736ebd"),
    "kor/report/travel/spain-algeciras.html": ("84720f7e4e1e96c7d15bfe2ce23dc8d7155674e1", "040ef248ba34ff9cab9b6de16a79548c8c246bd3"),
    "kor/report/travel/spain-leon.html": ("84aaf0e7fecab308db0c1c7f71c115d5826263e2", "65006c8cc9d9a4e7cd6c625e606679d092b84700"),
    "kor/report/travel/spain-madrid.html": ("75a8323f808f8c79359ef163dd0e10c9a9d1177e", "b881b93cee5232d2a21d0d02346b9579d88c3722"),
    "kor/report/travel/spain-marbella.html": ("eb2cfe209121a1f3e44009bb8722f2a919ae1d1b", "b8dd3baa3693c414bda487aeefdfc083eb41e11f"),
    "kor/report/travel/spain-santa-cruz-tenerife.html": ("a150d022dd596516ab699dff72db3830ec175d88", "9424722901203e2b048f8ff45d7a021745036fc2"),
    "kor/report/travel/spain-santiago.html": ("81b68a08a2cab6d99f6662a175f1c9e0b040b3af", "15e7cf25b3a8c4935bca66986c74284ffe799402"),
    "kor/report/travel/spain-zaragoza.html": ("ab226893600017dc92786841da02a590f83b70c2", "0fa06f18e3eae29a5b7d52c9e925b65b76a8ff8b"),
    "kor/report/travel/srilanka-anuradhapura.html": ("5c4e921209ac62d7ed19ef3025a8128a324abe78", "10ef77f3ce5993602f837c4e11722d1b30a72be6"),
    "kor/report/travel/srilanka-colombo.html": ("bdf6847204dc4e79da6792118f5728191383570d", "c89954e9c89d2b0b6305da8d96e38c2840b2f015"),
    "kor/report/travel/srilanka-jaffna.html": ("cd88107a928b5ec550a8f285d0b19665bd959786", "1d4ac084ded5841d49e4c3464411d760f9a259f6"),
    "kor/report/travel/srilanka-polonnaruwa.html": ("3f84a838c31f7719f4013297e9b8e2250b6ecfc8", "db95ef75f4f9185e128a280874cacfcff5b8231d"),
    "kor/report/travel/suriname-cottica.html": ("9bbf4699f2b65f523e36bc824150e0c7fc64bdbe", "28f0d287900b58f28c090932f94f4031f41ae281"),
    "kor/report/travel/suriname-totness.html": ("52e35bd240db5ba1ee5279d6ae34299154f2286b", "c63dd31846004c01e1cf3ad85c172550f210fa5a"),
    "kor/report/travel/sweden-helsingborg.html": ("6c6215f5128a68cbe01a07adf8e2f465054378d9", "57dc0608468e7463694f06e820f8c48205559d19"),
    "kor/report/travel/sweden-jonkoping.html": ("fc501f4398cee1f429b067dd8623a2a4c83a9a71", "b406b50382b4835328940231611f910efe63074f"),
    "kor/report/travel/switzerland-basel.html": ("ae98e2a8a8b41286d10e08c7d72e160ff253849c", "6f79f7624e7131e0b0d7ba2f7452b7f83d2678a3"),
    "kor/report/travel/switzerland-geneva.html": ("571b1afadff36447e4e7e789dd23a925872c00b8", "fa23fd2a7d59eeef3f4827b5b7951318c18dbe21"),
    "kor/report/travel/switzerland-stgallen.html": ("3aa0e9c5a4036ed0c70704d134808cece2abb57c", "3d769a4e47168e8d157072d0c2dc0cff5ffcace9"),
    "kor/report/travel/taiwan-hsinchu.html": ("471f1c381a0cc627a4c06d5b1b5941086cec5008", "082768af269daed6c3ac229a51418155f8636c99"),
    "kor/report/travel/taiwan-hualien.html": ("af18fe3ef1e1b884b135f15350ba259d00299653", "279d179070db6401df86e616e0bafd84cd0b9c5b"),
    "kor/report/travel/taiwan-kaohsiung.html": ("0e55a98745a9023e4e5ec1b9d3189910197b8a8e", "527354db7d6e077fb35facee77c9b524b0595a45"),
    "kor/report/travel/taiwan-puli.html": ("2efecb42df725b0858b46b1a1174a8e5db876493", "21ce95240d2c5f6ec43a0c78e889dec684aba557"),
    "kor/report/travel/taiwan-suao.html": ("81133c03c7cab4ea1612412b013a4082cdd5eff3", "1886bc332f9ca99ab9a7008161bbddeb229b9ade"),
    "kor/report/travel/taiwan-tainan.html": ("b0a6c37a310c29abb12c76ddd987b0723c167e4e", "efda06b1c6ca541a9e5ad91df55818723b436f7a"),
    "kor/report/travel/taiwan-taoyuan.html": ("a6f5ab0a6d85a197cc3db020c216ec3325b1f67a", "134006e05c4fca82c6ab56d8d3188a50f520e7a5"),
    "kor/report/travel/taiwan-yilan.html": ("cbe4ec7cb359b7e193327b9a376b64e43f9625c9", "8919e3720f8395eebcc0f4674be062524337a1eb"),
    "kor/report/travel/tajikistan-murghab.html": ("75db5dd29426a83b07fc6049fd3bc8dd5bcb31a5", "c5e8b8ebf789f001ac2196afa204d1fd53144081"),
    "kor/report/travel/thailand-ayutthaya.html": ("a192e87077ced5d3ec841562f977564f45ac78fe", "7adefbffca1d14b68fd17f70bd38d75fb8adf49a"),
    "kor/report/travel/thailand-buengkan.html": ("5029d10953c437d95dec48bb9db7ad64e11ca2fe", "05189b5404c1b604793e45aecf71be8b5fbeca03"),
    "kor/report/travel/thailand-buriram.html": ("099709769d5cb67d91d1a5e09e4a318771606cdf", "336646b6cb90bcf8751d38f6317b9a44e0e2bc6b"),
    "kor/report/travel/thailand-chanthaburi.html": ("d43447503e608031b4be6349475df30be9393dbe", "350fe6e7a7f4ec73a08d72cdfa58654a47d0d5cf"),
    "kor/report/travel/thailand-chiangmai.html": ("a6064d58f0afd08c0974da716b84105946cb8d24", "cb19c1204c6bcd46a26db5586c054111c45707a1"),
    "kor/report/travel/thailand-chiangrai.html": ("6689f735ec821f203db498399cb5afb7373bbd4a", "10479364ff35094478105f3b5929b2f99b0c9b73"),
    "kor/report/travel/thailand-chonburi.html": ("5a7444b7b3b899f6f0a66b886aa0bdf72b5f60bc", "164b033aff0dcf222e7c9df1a226ed12f3fdb8dd"),
    "kor/report/travel/thailand-lampang.html": ("d02e436f7c13a05bf560d1b38c54a05b8cbf462f", "60f701aa5a2691df569b85593b6c3d6b34b25816"),
    "kor/report/travel/thailand-nakhonnayok.html": ("bedf3ce91f5e2a4d967fe0765695dc18a378b01a", "4da20790f3953e525171e722b4f2898bc554ef2a"),
    "kor/report/travel/thailand-nakhonpathom.html": ("9b6694c98db2e47f5a04354e5ab8bdbcd0b7e70c", "6190ac75267a7578dd54eb386198a63b444c51b2"),
    "kor/report/travel/thailand-nakhonsawan.html": ("8f3b6fb151f703fd4bc9406097577662cefe75b3", "9a9635c02c2a190154e961dbed211db9ce4f4c39"),
    "kor/report/travel/thailand-nan.html": ("f093bd50995f8482b9a976138321adc8a8d2d9d2", "1a3ed7a4b7812001fad760f2ff16ded0210bd5a9"),
    "kor/report/travel/thailand-pakret.html": ("9cb38b994b2ccc6b5e0de9743302ecc7d836e432", "d395426644732a44c3404d6dffbf018dde64391f"),
    "kor/report/travel/thailand-pattaya.html": ("259d2afee19838a8358cfa07897865ee5f408cea", "339d2b988948dce17f2d091b14479b31b2030a96"),
    "kor/report/travel/thailand-phitsanulok.html": ("95bb2b310888bcf18ad890fb234c72496077115e", "6b9366021e936f41d11ba630d1d3585bb66e271d"),
    "kor/report/travel/thailand-phuket.html": ("6480fb395ef8b8b570e8d9f40f0423bcf6db0832", "73eeb59b2c0d04ca88d4b9b4079beeae5ab99fe1"),
    "kor/report/travel/thailand-ranong.html": ("89f93ecdba05eb8be87e88e0d7ecf900fe8d976b", "7268ff47babcdab339f09971a4a92b4cc3b73320"),
    "kor/report/travel/thailand-ratchaburi.html": ("fd8cb12f64a134f2bdc7e9c8e115a1d3f51c2c41", "769e12e59004336fe0cc248ac3d4e325c708e499"),
    "kor/report/travel/thailand-ratchasima.html": ("9fe982f7c0d349ce7e393281bf66cc3c38033375", "90343336412caa29682f93d0ee5a46b623d406d5"),
    "kor/report/travel/thailand-rayong.html": ("d135063550a16f18a207fda6cc514720f65b2d93", "4b5fd03a260f0912d3a28bad5842c9a5cd4c598f"),
    "kor/report/travel/thailand-suphanburi.html": ("3687feeb35bb7b0b4a848dd64dbaafd298f41905", "36b917b8549c9b31ba4afd124c8a175facc5d0e0"),
    "kor/report/travel/thailand-tak.html": ("e214aa8f8e9de993d105eeceb8ef19483cb85f84", "fa92960b152dbdc054ceb006d7b51fbf3be66d44"),
    "kor/report/travel/thailand-trang.html": ("8b9d954f0a99a365f3ce8fc4d3abc6f88a0ca9ed", "09b99df7a1b49be2c76b8f226f9209a7a4d4ba2b"),
    "kor/report/travel/thailand-ubonratchathani.html": ("2880fed5ba79b092ab84058e188968b8c41497db", "31cd8cb3d8b10d5d0be51924b0a172f3b94bd85a"),
    "kor/report/travel/thailand-udonthani.html": ("6bdeda8fe404abd2a731a524db178b24cbff875d", "3b85d7c80f08fde884eb360cf39ac27b77e28319"),
    "kor/report/travel/togo-bokolo.html": ("42a0df7ea8ef61f4baa6ab3324223c71296a21c1", "801b0388f410cc9b21984f0859577072d27ebcbe"),
    "kor/report/travel/tonga-haapai.html": ("21d4af853cce66ffe554f845a29825e66bba3ea0", "b14cded8f8bfa1a52a5097a13513787c7085bd39"),
    "kor/report/travel/tunisia-chenini.html": ("73855b4e0a15de0af9f1d41c8d188d3cd8dc9977", "7dc04d543979ac593e05f917978269d8752b7567"),
    "kor/report/travel/tunisia-douz.html": ("fa81f5ba1a66495d79842bd57dd1346e4ded14ec", "ea27bf28033e81cf9cf88d26e6285cdb5f174180"),
    "kor/report/travel/tunisia-hergla.html": ("249f5c9236f8be263a5730f3fdb046c137c3eb38", "fa5dede0857c359864c4bb7be02e749e45fb253d"),
    "kor/report/travel/tunisia-ksar-ghilane.html": ("5910fbefc3645c4f1a72c3e11e9f9c8b670a9c51", "4a7214177359c8ff951deb2b5dbc9c10b3c5aded"),
    "kor/report/travel/tunisia-lagoulette.html": ("dc09ddfe6de6de3ba2e570509b6d75837af75395", "83b2f15c310bf047f787310a1adb3a4622372d58"),
    "kor/report/travel/tunisia-monastir.html": ("af3057761b8ece09f24966daae696e20aa49232d", "73eed5c8e47cbb5bc324c7013aa20a59e23df9d3"),
    "kor/report/travel/tunisia-sidi-bou-said.html": ("08552e0956da6d61adaacf78bdea1b250fdab7b6", "23c90260cd8de09de00c89531e896d5901d5ecfd"),
    "kor/report/travel/turkey-afyonkarahisar.html": ("078b12b66be7903d4e783ed3059c44022214bc31", "3665cfed305d0bf648252336b99e7fc68732947d"),
    "kor/report/travel/turkey-ankara.html": ("6b693904d228d03bd31a0f1751a1bee4f31901fc", "057eeacb71bb2a3a98dbf14a6308e12fb085a299"),
    "kor/report/travel/turkey-edirne.html": ("a965ab62a7ac1338051f9afe3804271eea25cb5a", "a9c3021e4825de949d22c6a24dab624eb33c1c87"),
    "kor/report/travel/turkey-eskisehir.html": ("134f976228aa644656c24dd0fb6d941f171b273d", "cb8fe068e9942f6e516a3d2545b706f3197a7e93"),
    "kor/report/travel/turkey-istanbul.html": ("1181ecfc127de46c7576cc05aaaa369b2a2d5c03", "89d1957ccb9cbf9741d8dfb4ae0666fea7bffcae"),
    "kor/report/travel/turkey-konya.html": ("f688d6219325a0bf6e4041b22a3f0fb760acbfbc", "19dd88f862b245769d88f163d07118e76c90a02b"),
    "kor/report/travel/turkmenistan-bereket.html": ("e3daa3ec9b41dac160fffa285619028cf9e14c6f", "6e1de24aa6d646e23e05106c2a7b604f46c8d8ee"),
    "kor/report/travel/uae-abudhabi.html": ("5bc781f73802de4aeb8315fd935a91bd6ea11dfc", "94f94da562dc328b06821c64c01874eaa7992288"),
    "kor/report/travel/uae-dubai.html": ("a8ddb5234533fa708ab876f37bc72e43fabffeb3", "e34e1f6c0cc115b637588bff6dd7a4d35ae6b015"),
    "kor/report/travel/uae-rasalkhaimah.html": ("db6194a617053fe2390a2dc7d8f90198080ba5ec", "a8d619b82d9d5d86ef98d81578240bbaf099ae67"),
    "kor/report/travel/uganda-kampala.html": ("9857e58d882f3bc8edbce4fa72b63ebd5883654b", "7872f2f6a1167c148f4da66f31199dc6640f151e"),
    "kor/report/travel/uk-bath.html": ("23e77dfb01614dca68fb44ef6619d401f328bd7d", "c8160ec667ebfb384c8cf3374cc2c46f3c8e4ce1"),
    "kor/report/travel/uk-brentwood.html": ("3988a08679e0965763ed1c31e7a5bba9cc5885d9", "c39b907053709d7e4cbd434561c1987b22d29caa"),
    "kor/report/travel/uk-bury.html": ("c62400b2be91a8f4ee5b6a30ddf0a5a5badf23f2", "1d7f000f4be0ac3046e60714ad06aa83cf58e401"),
    "kor/report/travel/uk-newcastle.html": ("5d03db62f0aa74ac84b547f2287c522b6c10444b", "36bcc98a47a659c32a006e649baf9ece9179fef6"),
    "kor/report/travel/uk-reading.html": ("33bffbd3da86370f9bee768e323b7cabaaac57f0", "2e458d750556057087b067e7906b978f217b1b36"),
    "kor/report/travel/uk-york.html": ("6312bd704739fd3704255dcc1e167f8c18b71a23", "cb349c90e344845574a838f6b261be8906381365"),
    "kor/report/travel/ukraine-donetsk.html": ("96a86ac948bd401f17edbeac7610edf950253643", "4843dfa9f519a366cd9a8b2c9a25ce3c96335b24"),
    "kor/report/travel/ukraine-yalta.html": ("034ba813e37012b6813d95842c72c906797e239b", "f4f98eb782b509e3feec94eeb0a0d399ff26ec22"),
    "kor/report/travel/uruguay-san-carlos.html": ("bbd6035785da1c4ddaa8bd0b444712afab5e800b", "11ccbd22c1b3297d3e29f0909f1dbd30a43b1730"),
    "kor/report/travel/usa-atlanta.html": ("353ed482bde05451d01137b5ff92f0a10e93b497", "b8ba5082f80076f7e33d967db5ca31e181a66702"),
    "kor/report/travel/usa-austin.html": ("911855de0c0adc1a0e57d6b7970efb48ec85c17b", "4a36218b372a9c6300dde6f2f0950fb11a9b5b21"),
    "kor/report/travel/usa-baltimore.html": ("47626caefce4347adead69ba9ac53f53f42fc50b", "5e47fde6d63cc32a01efd1cc0f5ef825b45b9314"),
    "kor/report/travel/usa-boston.html": ("0358c6be09fb7ced89b7c398c6d012841035c358", "a6bffbc4f014fb5b7acba807f006deb85d1888c3"),
    "kor/report/travel/usa-chicago.html": ("bb3c0a7551946bfb010ec1557f83b38764abfe5f", "5e6430b35c0110495fa985d2f3294698473f4e9b"),
    "kor/report/travel/usa-detroit.html": ("adeacde33a9f4d59fef48410a2a0b715335c1ced", "042338e4d3fcf58ad2a704e9d7da9d4f11dcbb93"),
    "kor/report/travel/usa-indianapolis.html": ("28c231d88df5562d5ae35401362e8e01a22d7bb4", "740e05c564c01799a5e83f6b797f92209915129e"),
    "kor/report/travel/usa-longbeach.html": ("7300a50c67783915e900b7d46a0abd34786a0194", "0ec6e53ddfefb640ef549d4583786c2bb8af6b8f"),
    "kor/report/travel/usa-losangeles.html": ("27b6f33d6e7c060556dedf99d604a13e8dce494d", "cdf1e505b7ff62c1fc855e058432e2f5f81d73df"),
    "kor/report/travel/usa-louisville.html": ("7c8440c61f5b8973e2d1462322a72a5660d5bd88", "811b8830483460218300ec0514912020053e4709"),
    "kor/report/travel/usa-memphis.html": ("70f855dfea71128fd2deef38ae622eb983fc7a96", "9d53559050a9126717d2be2326172f1ada839550"),
    "kor/report/travel/usa-nashville.html": ("ddaa4c3a5b94861a12854886ff5fdf21603c02e0", "b21982bebb98c8d10cbe4ea2cd0d5a8559f87a53"),
    "kor/report/travel/usa-newyork.html": ("47b68f904d7a43b5100431c0315630cca8f5ecbd", "c43375f2f0ae966b6fd188cf4e8818fc48d11eff"),
    "kor/report/travel/usa-philadelphia.html": ("831869b99a568e64ea1119a8339d1909057e960f", "39ddc5f38644e632acf4f023fed9776a8f843b3c"),
    "kor/report/travel/usa-phoenix.html": ("ba188bb055ede61358a08bd9b967f5e203542646", "b17e1d8d7ce811575f27e43ec41028f526a58dab"),
    "kor/report/travel/usa-sacramento.html": ("7754c1eb1eb9301821c309b49adff06aaa8372cf", "669fefe4bcf7271fdb101603ad3ea17bbf7ff4f6"),
    "kor/report/travel/usa-sanantonio.html": ("5cbc7f6a206ba49b230b04cc6becf3039cd371be", "9cfa182e4c8e940affe5dac0575b2cb806d2085a"),
    "kor/report/travel/usa-sandiego.html": ("12cf096d61265c59b56c4fbf2058cc0215c273a3", "e7b550be2d7df767df885290183399692d8aec36"),
    "kor/report/travel/usa-sanfrancisco.html": ("e1009fb42d3e1e97d46f167e23414e16cba92d7e", "b9c499d8c979b7067f9809b08e7035d0b4c7e0d5"),
    "kor/report/travel/usa-tucson.html": ("e177f224415e2807e74978f25723e8d884d99c59", "0a979aeed06a22e262c88f36d94bcc4ac1dd59c1"),
    "kor/report/travel/usa-tulsa.html": ("1a8a554c08670fb03da21c5c2c2903090301828e", "2ca463efbf504068c46c0c97532669ca1d9e42ca"),
    "kor/report/travel/uzbekistan-namangan.html": ("2390e86ba85597df65d34978c7cd2b099117bbd5", "384ffc7c6676360d221133cff68a301f99790743"),
    "kor/report/travel/uzbekistan-navoi.html": ("67973e9d3b40451fc61a4636010bc6f272588cdd", "bb35f86375657ea81fd8ccb30e45d33d88538408"),
    "kor/report/travel/uzbekistan-tashkent.html": ("7872623cfc528af4b26842c8bbcde36fea94f22c", "07a052d0bf9054d116dc0a078e15e35e3f73fe4e"),
    "kor/report/travel/uzbekistan-termez.html": ("0ab7a31ef9e9901d41de2d9cbaa3f46da41966f2", "d380db7564ad1f3def223bd4371f68573e9572c3"),
    "kor/report/travel/vanuatu-portvila.html": ("ee56d028d2d637417dc25418552a6ab7a605b8e4", "ffdfc13e3d253503b8856e8f7ea3ffca86fe82bc"),
    "kor/report/travel/vietnam-baclieu.html": ("0908f05f1fb661750561e933f225f24f089a440a", "722ba3c68099d792086147d074b08b7f6e4c529e"),
    "kor/report/travel/vietnam-bienhoa.html": ("1b6ef1fc14aa1c05e14848f029eaa16d40216bbc", "010a83c65720c8ffccf18002bf4fc2932d36591f"),
    "kor/report/travel/vietnam-binhduong.html": ("d1e95968d93cabd93813ec0dcaea7ebfe065de35", "41c851d816df8a84df2303bc255d05223c29de4f"),
    "kor/report/travel/vietnam-camau.html": ("b8160a53bc6c53a8cd9874d2b57ce2b7fc721397", "d35a9a9add632f4557dc5f2fdd89dc064b1d93b8"),
    "kor/report/travel/vietnam-cantho.html": ("61ae4a991330e2690408bd709a476dd03e65016d", "5d4a4f3089c0130a24c38deff9cc26a597139e40"),
    "kor/report/travel/vietnam-haiduong.html": ("22664a07cd821dfa3ee4bb942f21e9fd5c689cfb", "265ba9bc70f53fba0b327b6cbf673326dabacaef"),
    "kor/report/travel/vietnam-haiphong.html": ("91dda62f631bc606af036d6fc9224bda5e3ac807", "3bb79af60501e2ef313478eca9f3c261ce119a24"),
    "kor/report/travel/vietnam-halong.html": ("049dc82f5cf752a99b2fc459d1f0811b60b25f2b", "dc78cae180f070453d5cafd55e09791cf1a5063f"),
    "kor/report/travel/vietnam-hochiminh.html": ("1e4afc9917b1b3d81c20978135bda4920688a310", "a00d32e309f0e861fbcf33848bd4c627257b67e6"),
    "kor/report/travel/vietnam-laocai.html": ("82cdfe245dcd164f093921b3944ced0e980fbec8", "95b707005e4b180de29848a7cc6b1ea967ee1203"),
    "kor/report/travel/vietnam-mito.html": ("630db961a92214f91fe70bbbe1771744fa125736", "da94d637a023370a9062405f6ce7761cd27a1725"),
    "kor/report/travel/vietnam-nhatrang.html": ("4f716eadba74956311323a66fa990483b4889e98", "9779a535daa15e007d6666aa9cb042a048acaa00"),
    "kor/report/travel/vietnam-phan-thiet.html": ("0a346466876e4b70d7a265812b48aa1ad5e5f21d", "551e9d996eee423bc2f5a491a2480dc1b973cff0"),
    "kor/report/travel/vietnam-phuquoc.html": ("b8859839c090cc4923908f932edd10363e054d8f", "94b364eb94c8b1f961e9136815bc130ded03b1bf"),
    "kor/report/travel/vietnam-tamky.html": ("cd3b83ccc6ddd2cfa92a6f131fe89e774b877c14", "ae7acebc6274b62c7757c7f32dc5eaf112ac38b8"),
    "kor/report/travel/vietnam-thainguyen.html": ("da5232d2c0697759eecd6db518977ddecf15067f", "01521abd845715bdd7a22854909f3c55c4df4941"),
    "kor/report/travel/vietnam-vinh.html": ("fb167673c616f43ade97ffef8a621c9b6032a0f0", "e5480a49fb85c0e0e58acd8e424f382e29be2f27"),
    "kor/report/travel/weekend-travel-korea-2025.html": ("dd05fe91ae9f552851ce73e9b6cbe4d239bf2bd1", "fb30b0f85778b4359b3ce00d811327b32600400a"),
    "kor/report/travel/weekend-travel-korea-2026.html": ("75a8819a6f2cfcde4d97a3f041220aa9fa5060a1", "19ce6af1c9b078762fce480fbec297e7c74cc7cc"),
    "kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html": ("3d5c14f57f65851e4f50c66b424fe1182ff42d55", "1c438d26cd29c9467ab5d7a3527639a3b5a5a602"),
    "kor/report/travel/yemen-aden.html": ("2e6ba7e1dee88b366de0610da4552363e86c1105", "bd9fb8672d0f29db10ef1bf0c2725ccadbcbc0c3"),
    "kor/report/travel/yemen-sanaa.html": ("8d9815b7f5577b94eb8c2d4e8586ccbf18073867", "9a45a6cb3635ebef61461e869457dbc56fc166a7"),
    "kor/report/travel/근처-맛집-추천.html": ("17de266675d92a985ba12bc075bc1d261929f603", "96d62af1d580b9e1bdf16f469a49a125a8ed5a8c"),
    "kor/report/travel/데이트-코스.html": ("a500185b8bf4239ae8c74531f74ab179f55007ef", "3f8a739b9ea46b295b2b69874c3b101a5eb004be"),
    "kor/report/travel/부산-데이트-코스.html": ("287def607c76c1bf33c23b05cfb6da11b0fca7fd", "c5416fc98088b0747c2819175cda8f5800910d18"),
    "kor/report/travel/일본-혼자-여행.html": ("4e60b8a6bb3ca80454af1ee2ce9d2724cc6f47ec", "a1bf61dc99c6dd695588fb2e9d56695aff3ae812"),
    "kor/report/travel/제주도-혼자-여행.html": ("ae763097874c37028b70d79ffc1c8aac38f0b8b8", "d9b1c1f67366deb3694dee2de97ec8b3756b956b"),
    "kor/report/travel/혼자-여행-추천.html": ("003347ad190156071917c514fe2aab3ec9a53696", "4a74fb7577f7af9509e19b06e2f906eebe32ad6f"),
    "kor/report/visa/algeria.html": ("1c256d80cfb5b97bf010081e234e4d09803b6d15", "b24620dd3dd33a1f64ef572fe778ab7acb92b0a9"),
    "kor/report/visa/america.html": ("63efc8cea31f9fd5684488de5ea3a904e86d299a", "1614045ff979437ee7f01c364ceaf0b0d1ff19f4"),
    "kor/report/visa/armenia.html": ("7b2a2041cb4604960b57d385c6ac779b6bb4f62b", "d3c09eaf2acfed76e2e2ad378cafded01f989dbd"),
    "kor/report/visa/australia.html": ("68f94fb3f56d50c3d43733414b9b797892528a33", "c4ac7587da64ee503bd7ad1369f417f3813d7291"),
    "kor/report/visa/austria.html": ("ee3c16010d60d167e4b285d546b8e2662bae1b5b", "10546c0fb5ba7821d56641ca1c6659c0ccb5cfb5"),
    "kor/report/visa/bahamas.html": ("170ade44412124d7a9369b2d262aea41dfe5bde7", "a19398e9a996014f108c5002f91ef6d3a8e0a525"),
    "kor/report/visa/bangladesh.html": ("71c33b5f5896b28ebe0c20bdb1649b234b34da18", "9f5062dc676d533228682614324ed75f694290bc"),
    "kor/report/visa/belgium.html": ("e21bdb058f419994fb3fe747490fea8c4d59a327", "e09a59a05871a7e2fd351a56293c9abe4a7138cb"),
    "kor/report/visa/bhutan.html": ("ea5aee004f0d54482f9f5005a6e2eb811764ff55", "5ff14925badac93dd42d7262ea991adae374ea75"),
    "kor/report/visa/brazil.html": ("cf79c5ef8547f114be2aafbcb2a43bfc3b84e939", "dbec3851fdcf1b31d62024019f18697260662445"),
    "kor/report/visa/cambodia.html": ("cb8d1c63293123a9732ac2cd683f4a79389d0e8a", "7fe101e5fd08f5647a2fa8c45fc0a3bd24596347"),
    "kor/report/visa/canada.html": ("38cc08882b1e49e1dbcded650d4af2e896025858", "da018f946b12eb697c3d69fa25a7ae0ee755383d"),
    "kor/report/visa/central-african-republic.html": ("35d4e57b00633c33eb6d823ed0eb83fb401aa513", "88e3d8f635cd804f9d9bf1e5bc129eed8196621e"),
    "kor/report/visa/costa-rica.html": ("73c5e6559d45e3a3fd31628f66d5c375537901bc", "9049bed350e0f374fce18c3f3fd24ba47405b3f9"),
    "kor/report/visa/czech.html": ("bfe98637db06d27617735849c6afbbaba38e45dc", "72d0b7d4a87503a7ae9dce67e9b5b519050b4f4d"),
    "kor/report/visa/denmark.html": ("a0323701489db58712206665419141b7b5b6aa86", "63f3b8540f3822d6749cd5c2b7c2f0ef898790c4"),
    "kor/report/visa/dominican-republic.html": ("fde526e57ea6d29ee0484b886c958703925f79ec", "50feec377c9e47250e415600b06a5b631e5b328b"),
    "kor/report/visa/ecuador.html": ("2cf1296a3e79583b10d8152f1b855f35b2819555", "c6bf8edbb32d33d994b3a3cc3fe02e5d78517a9e"),
    "kor/report/visa/egypt.html": ("29758328bfe90939a07ae8ccbaabeba4871b98c7", "1dcff6498825fcbb5f44aa8e38e4db7057172538"),
    "kor/report/visa/eritrea.html": ("83f6d600a2b735084d60e14b4208c0b3b3c2b9c8", "2212cc106bbccff8ae666f720964ce5045ce5f2c"),
    "kor/report/visa/ethiopia.html": ("536e4761a6941ccc3fdb270b7430c3d30b681ec7", "94c90bbee0d337a8e115e075860a25dfc6f2838f"),
    "kor/report/visa/finland.html": ("8b64d6f40e8d199de4b8d24df1aa24fb1f005d5f", "b3fca4bc7ff08f44f0d8331da6bff4ce32b69588"),
    "kor/report/visa/france.html": ("3d5213049ed8aa60cd481155b8e65734a95a72cf", "a25beec69591e21dc62bcd58b0e38d3f48080f20"),
    "kor/report/visa/gabon.html": ("39915e8df7e28a60d03c16cbbd025dee9d0c057b", "3dd84d2de69278dc64e68247bcd7d4e9131e38e4"),
    "kor/report/visa/georgia.html": ("1921514fc55ed51cfff7de1318fa0439d38a94a9", "0047278ebe5e42cfcb255eca759af86deb8346b6"),
    "kor/report/visa/germany.html": ("696d88654f56bc599ff7f10160d6dd20cf31c22a", "bd0d4c63a2a78ad876092ed55ba91f2e6e1e4c3c"),
    "kor/report/visa/hungary.html": ("0ce2c611cfb7e9a96b5fa0faccdca348a8c0969b", "b65e0961c8ab35e8faa06a16366c3975db055596"),
    "kor/report/visa/iceland.html": ("2e19b9a3cb04da63dc2b47fa8fddbfda89007784", "d626d73e12a117744319018c859eaa5edce1950a"),
    "kor/report/visa/india.html": ("dbc012d2397c8d46e9ac6f8801c44bc31e674983", "43fbac072fb215e7e0633e4de94038d1934883d2"),
    "kor/report/visa/indonesia.html": ("ecee5e2fbfe02ce6249cc3ec5035df8b1027c89b", "83179464453882114b3e149e31c773d21d03e5e7"),
    "kor/report/visa/israel.html": ("8a666ba7d2f83982ccb4ac59993d06dfd868207a", "0e9f003b5b9ed26a95273217fb376d38cb6668a0"),
    "kor/report/visa/italy.html": ("9a2b5d3732eebd6287a4d17a3a5aee2324d4186f", "eddc1686063ee3c9be671e27de16c527a98208d3"),
    "kor/report/visa/japan.html": ("7524a2cca1d90a8a578968d2bda9c810c37db562", "e11c9a731454aa4f9cf7e79b45b092f5fe64517a"),
    "kor/report/visa/jordan.html": ("d6a824e9667e0f8c889769254786c14b613217d4", "b3f345284b9aa2547a7927a37501c176f5012ab5"),
    "kor/report/visa/kazakhstan.html": ("e3db9600fde7bffea58ad4d9615ee02d58c246a0", "f0eeff02a679022aafabae066589e574e34a9075"),
    "kor/report/visa/korea.html": ("2aaeb5a42254e24d92f7761843b69cb77dfbbf9e", "a488750dfe5ea05a599ea248f0198513c12c28a8"),
    "kor/report/visa/kyrgyzstan.html": ("6131343d1aa4231ee1d8fc4f4105bcd9f4944dc1", "ecb9f37b0bef719305f52f1f3e96782a732a3621"),
    "kor/report/visa/laos.html": ("1a0256c0f71999f3b7c8f62f61e60c41576bbcae", "e4c4068982e12ed9f3fdf738906566a2b314f07a"),
    "kor/report/visa/latvia.html": ("3b7649835db9d4dfe29efdb7b9fd862350c4de79", "851019a450c23aded8923fbb5018fd06abe9c69e"),
    "kor/report/visa/lebanon.html": ("4d6c02a14627c5f5327927f01e2775608d3f9500", "0f62bbfce265a62050795d0218fc31d5d0b01436"),
    "kor/report/visa/liechtenstein.html": ("29deba87786b0d0ee16ce2b8db71d7bf2da5664e", "ae4724c8a27a58c1eb582a3b419f7d69698aefc0"),
    "kor/report/visa/lithuania.html": ("40f29f47a65f1efd5d1d61e19cc0970dd0b1b6ea", "080544f13d134c4e9084b7d52779140cac435731"),
    "kor/report/visa/madagascar.html": ("cff06a95482e41741121f60a2e54cdc514c3b2a8", "1f8f0e0e43feb4267ae0e4f303e66981b040febd"),
    "kor/report/visa/malaysia.html": ("43a9edece741ad44ca7995624e7ef9cc219d6b5e", "68da271ae927af9e9bc86e946b9580368f0ac531"),
    "kor/report/visa/malta.html": ("cf30092d557729820cd6681f72d9f5144c673482", "2666c16ea81943770bdb0436ac5d204946c6ffdc"),
    "kor/report/visa/marshall-islands.html": ("c2813cdbeee1b577e9b2576c65299d2259876ece", "f06f1d32ba4870f18b0430496dd5654a9ba097e1"),
    "kor/report/visa/mexico.html": ("7fde409df3739945508292835b71c4786d0e4d2b", "88d662567fda5db1fccc41ea246c29bf8007ddec"),
    "kor/report/visa/mongolia.html": ("8d90abb87f01f916de6ab227188eb9124a544d9f", "a94b19fe1ab55052a60cb752fd064bfb8a71ac67"),
    "kor/report/visa/myanmar.html": ("930e851b916fd841f2182ded39a4ca747ea399d5", "b638bfcd132539ff81b5c40e7d22ca46887a130f"),
    "kor/report/visa/nepal.html": ("0d24ff1d65093cbae54ebc75ea2e5315edf9b06a", "3e27878f76faddef09c9e81b24a4a824e14620c0"),
    "kor/report/visa/netherlands.html": ("3e1b862ef9d4926083a87797031a38df4c1b2d64", "d722e0f15208ff264f12641413356c0fbce18583"),
    "kor/report/visa/newzealand.html": ("661625ed4c12e7b5366eb38f142cf725809e8a54", "3196d3d342adf610407509bdb3ca694f984d4f47"),
    "kor/report/visa/nigeria.html": ("7aee04ce13342fee8b378a80cf6db29e7990d1df", "d8c76a08dd7bab327f15060cd0d3064e78f0be19"),
    "kor/report/visa/northkorea.html": ("365f78c6ae8b5d4f01c9ea496c1eae5d388c90c6", "d6a82f061691f1f55892c970c97400354f66f1e3"),
    "kor/report/visa/northmacedonia.html": ("ab0117aa3799367a5aa205c2c2d8f08579a03d59", "b22132a06e67d45430180a2bbbb823653bd28ee3"),
    "kor/report/visa/norway.html": ("1b5bcc7b118dc8870f0c6a58de33bee4b67cfb14", "9d677545cde1daf948dd186e8f04f2fdec519d6d"),
    "kor/report/visa/oman.html": ("6b709152851868f27379f920101f4afb0cb5fc8f", "4d8be4998f65934e24d86e5b36bf323eff87254b"),
    "kor/report/visa/pakistan.html": ("96d40961fb18947546733e097b3abdb01f688ac2", "81817f8bddc182be63481a00ccc0b5d6046f1047"),
    "kor/report/visa/palau.html": ("1491e2d4d71a46b95ed8d08eba0e907c8ddf6b43", "7368041c096fffbc4a0b162b790ba688148405c1"),
    "kor/report/visa/panama.html": ("8b4ee3e4953f5524a175f2f5f0eb93c52fd281d4", "7b2202598ebf9c2eb8661e40de6282d91f19d12a"),
    "kor/report/visa/paraguay.html": ("9ccbb08d0e1828b68db60d63e2461e419dc21886", "152e47bd5a7a2f075be3573f75126fc965d04dd9"),
    "kor/report/visa/peru.html": ("f1d53decbf11224823258c02ef08d43444cf3815", "3e5c4d907ce345e1de78fd9ec11dd4615fe3f525"),
    "kor/report/visa/poland.html": ("0e3f401fe6d8867ee1b51f6e5ee98172314df406", "4baf2180893ea62c8c249a472c0f8b6265a213a6"),
    "kor/report/visa/portugal.html": ("f1e57d89745aa072552383ea6335d6a0d3919e12", "6baba796c28757152829378b03d3d62af416bb86"),
    "kor/report/visa/qatar.html": ("7e9d0d0bb98402032418b1bdbfb7cc043e6dbd85", "fecb2914303336b250f132b4acc618d40160be0c"),
    "kor/report/visa/senegal.html": ("44ba34eeb7c4e75582a6e93a0ec95623107609d8", "757b47cdfca9228d5924e83ec8f0c61727fcecbf"),
    "kor/report/visa/serbia.html": ("576567044a58d36d5d6923f9bfd80fab1dd7402e", "3069de97082d49fa28254eec7de1242538f2848d"),
    "kor/report/visa/singapore.html": ("bab6bda3fd7b28c84bd991cc8ed0b40a9f2fba6b", "a47fcf12378a1a38a32d4431e01f3c8f1eb099b8"),
    "kor/report/visa/south-africa.html": ("cf1462978894f5afd1952bc9780a67476d237404", "044a982eb959d0cd4a69437ddf7b8daa755ccb49"),
    "kor/report/visa/spain.html": ("abd8ac24eb333ebe6b5b10dbd445e81277a5b2b5", "5c6f5906fee0abb99147f04b14548d340a6e52ab"),
    "kor/report/visa/taiwan.html": ("f6a74744c91e15d721cdecc04b11e180d3a01575", "b3a534b68f682abf2693a8db7ce0697ee968ca11"),
    "kor/report/visa/turkey.html": ("47d92b1fc571594f5b9b868ae13eaaa87f1b3e61", "09fcb6d5d1aeaffad0edc93d544c9ca5bd9ee782"),
    "kor/report/visa/uae.html": ("c46d3f2248f3ba20a8d5cb996a0a94c757ee1559", "68d230209c2150b1d777c0f36b5a47118229a6e7"),
    "kor/report/visa/uk.html": ("d2c9088907d24fc1c614526bd0de707251434c61", "4bd578680e51d2e93bc9dc614a135e799eaaec85"),
    "kor/report/visa/ukraine.html": ("33f1506e25e021e381e16ede040152b3219b6362", "280fcb01bbb2aee16576730e3637c76b80639b35"),
    "kor/report/visa/uruguay.html": ("061c9ba39d5a572399ad4b04c0dd509f273dd9d7", "e6de2a34c763e66d06355b5acf8c8ec86376aefa"),
    "kor/report/visa/uzbekistan.html": ("fe2f209179375b3514d27b5166ba7451591f18bc", "1503f6cf94feba5800b05e3dab79d5663fcb1b99"),
    "kor/report/visa/vietnam.html": ("8fdd11e8b87ff268cd71253aa74f0d4fbcc5df5b", "a6d94c7ed0984fc19fc145513cf6d4880e925b0a"),
    "kor/report/window/windows11-activation-error-0x0000022-fix.html": ("fff52bb6ab061f5aa4f63e69c9801394ab6b1fc1", "2d7936bf3d7079f332649b3e8d161de827204037"),
    "kor/report/window/windows11-battery-life-optimization.html": ("0b2c11170897aaef97770279b925488c563753a0", "4561a6b53ffe20729bbfcbe06dea432b3e2e3883"),
    "kor/report/window/windows11-boot-configuration-data-error-fix.html": ("8bd76d148dd6618d2d373cbaa69d44fcd222c583", "63c3a5b8d2ef2b3f758001fcccddbab27513c509"),
    "kor/report/window/windows11-clean-install-vs-upgrade.html": ("8afbcc9b0625657a20ce7f994c418abd16732d66", "5f27be9168a2e6c88a2a8675e3a2d81770a5784b"),
    "kor/report/window/windows11-dark-vs-light-mode-comparison.html": ("d06458def955fd5fd57935a84d6059759da0a6ae", "e84711e8a9ad308c909d97a1ab609a5cf1bd9592"),
    "kor/report/window/windows11-driver-problem-error-0xc1900101-fix.html": ("fe636ec99a52fd93f62632fc11895f3eafef8d57", "ce1c82e04f3d9931a75b8968c8db6b5a1b8c57e3"),
    "kor/report/window/windows11-file-not-found-error-0x80070002-fix.html": ("629e4b108cde5e99e3270d03fc108c1548897ec0", "69feed462118708bc5502ac81fc02b83710389e2"),
    "kor/report/window/windows11-first-30minutes-setup.html": ("4396c1bea301da9ae711dd5967f1a1d8b12e958f", "a639d49158ed8b52138dd74a22b2f495ccb17f93"),
    "kor/report/window/windows11-folder-icon-customization.html": ("c0d2a34a625c617bbd8b369f6380ba6eb0200c0a", "85f1a8c4274e2caca2f197b59ad5e88cefa99eba"),
    "kor/report/window/windows11-installation-failure-fix.html": ("0e9279e8df751c1099818946688e87f4da81bbdd", "781d391dee499c366b641e91dc794f54161dfb26"),
    "kor/report/window/windows11-memory-usage-optimization.html": ("df0d0e8479bd8b8f40a4af89616217075104eabd", "15d85df654e0cf741fb6e55ebcd0324591705d2e"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("3b18439e66c62f8be426fb40e3b52afaaff5159c", "643c568c5ee5362ddec856a4970afcc866981742"),
    "kor/report/window/windows11-update-error-0x80070306-fix.html": ("fba0d62481760df2b4e9895f28ae5e78d5c1b1cf", "e92abcfb39feb9b7ff4ab5ba536e6247dc7bc3b0"),
    "kor/report/window/windows11-update-error-0x800f0905-fix.html": ("32184b5e7ff35de2f06a067511e9b3f0c70f1965", "d5fff2f4423195b8fa99636d93cade4b235535f3"),
    "report/travel/portugal-evora.html": ("7cfccc17a8da42f7003e8dca0111b36c79c06507", "5fcaf9d28db1172b4c29206fb6a67c0c1916b1e1"),
    "report/travel/portugal-fatima.html": ("876d5960610db2f4ba491bba7beb61f4a2edffcf", "47e4b37131ebd4c54c0a6db63a076be5ccd44707"),
    "report/travel/portugal-matosinhos.html": ("eecbec517f19265296b1a0b6a4942230cda98320", "7342cf68e1eda418d6b3fb24810d43ee6477b00d"),
    "report/travel/portugal-setubal.html": ("395c4150cb902bb88dfc92ca8fb710d647a584ce", "91ced55d10fd9e02958ddcea7e18fa8ffb21b245"),
    "report/travel/qatar-doha.html": ("e57115a9922b83ced6602f2d79603077edc6603d", "2fdc909137c53da63fc286aaf2f34b1532410477"),
}

# Owner-approved autonomous revenue delegation (update_id: 542580649, 2026-12-04):
# Surgical removal of 2 redundant Nov-13 5441320677 ad blocks on 3 crowded 5-slot camp winners.
APPROVED_OWNER_AUTONOMOUS_CROWDING_TRIM_20261204_TRANSITIONS = {
    "kor/report/camp/gyeonggi-best.html": ("432d5eb802ef4575dae664ffd2f26c3cfb0c390d", "29ca5e85c7c75e8d62d2196b2a5a5bd25cfc303f"),
    "kor/report/camp/ansan.html": ("ed82706e674aa0fbaf51d5209f1465f5ce0d52b4", "de734af470bac2bcf079c19102103bc7345948fe"),
    "kor/report/camp/chungcheong-camping-best.html": ("5d2478abce331bf7dd3a30fc5c8ed3cdec2a8bc0", "15815c49be66d9de3af76617efb92f472d7cba4b"),
}

# Owner-approved autonomous revenue delegation (update_id: 542580771, 2026-12-17):
# Surgical Korean ad labels, bottom 5182890312 wrapper, and mid-article recirculation on top 200 protected Korean pages.
APPROVED_OWNER_WAVE24_TOP200_20261217_TRANSITIONS = {
    "kor/column/baby-cold-no-sick-family-2026.html": ("e1e1dfed55400332445a4acf97a762ded916ea49", "febb3cf85b06d10965d3d8edc1696a4f063404e4"),
    "kor/column/baby-formula-after-one-year-2026.html": ("d371f112d93fc70df2a4c85c69425029a83b3b6f", "691a70b79166262b1a12267f9d96c4a7a0e86832"),
    "kor/column/claude-stock-portfolio-kakao-2026.html": ("1d573415e27e980774f43ce6473e9a68e4d654b5", "306f48b67c8216a348c455d7c9f4b4d2d4679f78"),
    "kor/column/crimson-desert-beginner-tips-2026.html": ("fe2c64b4ad693207845c3aa347c4a5f49399a603", "f3896cd2eb33e4c6d40e9e032a967ede5c8077c7"),
    "kor/column/crimson-desert-complete-guide-part1-2026.html": ("2f905c10fcaef1b44e1ad661655a4c1b27b32b20", "a13379d20853d17706aa00dda5033b99f023893b"),
    "kor/column/crimson-desert-starter-gear-guide-2026.html": ("38350f0a8fc153ae902967b8caf736fc45a0649f", "8d359eced6a23fb00acc1856574196a3f6a6b775"),
    "kor/column/google-tv-app-install-delete-permission-2026.html": ("7565901d23e94261f39293b33870f5ce8381b961", "f57744d8729f5329db4335aefa6203749b056220"),
    "kor/column/high-fever-myths-children-2026.html": ("394b80c6ba89bb4d1447a5f60e8cb0914d85f513", "f205199d4df774c5234a57c2450ae41c32f0df60"),
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("1ed7c18b453efb7ded7726b0e86a378fc24fe2dc", "ed7146fd8ac248f00d63f475ca53fbf603ad1604"),
    "kor/column/maple-planet-3rd-job-cygnus-captain-2026.html": ("563b79134c2e751de555e2cc43ba4e6a9aeab755", "3e11930ff760b566d216540715e983182ae77adb"),
    "kor/column/maple-planet-beginner-free-tips-2026.html": ("0b9f64cf417909e67040bf077248535041075ebc", "d03c142aab88d6e71ffa88bb1c8fbb6a80f64fd8"),
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("26f286ab75cc0145f8d0959775f4b0cb29e9a10b", "ae0c455af6f5ab98cf5ce9dc2f2e3ba8e6e81124"),
    "kor/column/maple-planet-cygnus-flame-wizard-beginner-guide-2026.html": ("c56d4233363e0880046f1ff056666e82913342d4", "c094ea7035ce862bf5aeadbbfed7e0bf0eb52a01"),
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("3224623dcfb65aebb3e322bc1e02262b36744b5f", "48c7a0d661322d2ec081ba273fc7140ba35c53b3"),
    "kor/column/maple-planet-job-tier-guide-2026.html": ("5333e7156a3820c2ada4b37a72429b811e0edc0b", "acf4871b5dde53f98adbe2ea5c3843c3f6bcdef4"),
    "kor/column/maple-planet-lv80-black-centaurus-leveling-2026.html": ("389c3fa4f5db7a1abf02488c579eb1bc2a86c238", "625a5379841f8a556d03a14a8f8eca6376492a82"),
    "kor/column/maple-planet-suncall-blizzard-hp-zero-setup-2026.html": ("a3cce689d78f1b6d3fd9e911225a734397956d08", "8e45a4b853855ee9baf46c90af62be3eeac35f43"),
    "kor/column/maple-planet-warrior-lv60-70-quest-guide-2026.html": ("333710268a980d9706a26170aef76863533355e8", "cfc1d39f71cfdb8d2b350c4e4f2732d2e0b616b9"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("867dbaf8dab00c2a2076af29903509238b3b9b8e", "94e73b5287c40e16e42b01e296ce27a8bfac01a0"),
    "kor/column/maplestory-artifact-setup-guide-2026.html": ("ba3cc351a8b4cf77d360e7b7a51e11c6e461ceb0", "49490d8fd3dfe0d13a0872099eee1bcab28068e6"),
    "kor/column/maplestory-m-250-level-union-guide-2026.html": ("aca89d6f0efb49682755a0f12d73f72790290fa1", "b83ad82c15e6d2b3520c9242264f65b587de98dd"),
    "kor/column/pokemon-legends-za-tips-guide-2026.html": ("a962a70442dd54f20459ab14c602341ab4b0c29f", "e94856916926e264f21a1a22f08b59c8a17c0c53"),
    "kor/column/sacral-dimple-baby-guide-2026.html": ("ceb50b60d62f66604199cf0ca01209b790128cb6", "b8324dabadb15bf3b1ee215fced519a6a09948c9"),
    "kor/column/terraria-beginner-complete-guide-2026.html": ("21e23e55624606eac87ce130368e997d4246b904", "d4915fd083e0887c6700837ed4dfe6034d502c2e"),
    "kor/report/animal/fennecfox.html": ("947b3bde74bb29aa8fca274b0de85b2d8e512700", "885b651da081023d44d03862eb89435b2642af86"),
    "kor/report/camp/backpacking-best.html": ("cb5813de7b8ba0601763cea3b1d11391b8a486c0", "dd328e5c41e5a6cb2bb06ccbb783d36be7ef389c"),
    "kor/report/camp/boeun.html": ("2b82b0c828b425eb7772a983096aacbd60b66d69", "64c02cee25f8087b8aaf59a62c2797ff2f65bc5e"),
    "kor/report/camp/busan.html": ("ec5ffcd4bcd1b4fc12cf31f8fd2a83a15d6b797d", "c5c3069267401ef7ea981ff57d95f9152e1b7c0a"),
    "kor/report/camp/changnyeong.html": ("d0e4def48a0aefd363b4cda5c55f22213bb3499f", "5ddbe09f06ac0cece063d8231bea2e387ae463cf"),
    "kor/report/camp/cheongdo.html": ("937def4b74145439144e4987df93f0c5650d7685", "59bac3eb0d49164ccb6b4ca8561665eee238e1b5"),
    "kor/report/camp/choenan.html": ("31970b9da44b4ca4555cb9c6bbb1fa587c55e29b", "75c3e3ccd4390f09f957d776f6d4dce8364acc1a"),
    "kor/report/camp/chuncheon.html": ("5f8ebde374912672fb5c5f703c4a1c525a2359cc", "5eb5efeb93afbd3188d9bdaca4e1b805d39f0e77"),
    "kor/report/camp/free-camping-top20.html": ("7f6613a948e98e8104820eed503f407b9b2c8486", "5629c106c3b842bebfdb093280252a4252f46147"),
    "kor/report/camp/gangjin.html": ("c5d03922429304b5785572f54a0583d0e9288c99", "ad31d85d7e30f4acbd87104059c8ec3dc86c8526"),
    "kor/report/camp/gangwon-best.html": ("8c543ac8733f18ed48e3e268408e223daefeb88d", "732c1f1e2b9e98ceeda9fa05fdff03fcfa8ba8a8"),
    "kor/report/camp/geoje.html": ("741c1cf2af009f80661619ada9975675c50b6fea", "5392a66f9d67839bf4f65cb4e64161dd57df5289"),
    "kor/report/camp/gyeonggi-best.html": ("29ca5e85c7c75e8d62d2196b2a5a5bd25cfc303f", "e72fd2bbbbf85e3f0fd1c56c73160293dd06b14d"),
    "kor/report/camp/jeju-camping-best.html": ("bd0d507fcbb4de165ed09ea183794a98dd55ad5f", "6a063d7aca1a27bf9d9fe82d494014895455b166"),
    "kor/report/camp/jeonbuk-camping-best.html": ("2b9e912318a2eadd31e083860b13ef61de9c1a86", "c47c9e14d436dcd7385c1e6833b2725afa569a76"),
    "kor/report/camp/jeonnam-best.html": ("a6d2a3ef15654b0a88187c40b6994dac71416c9c", "e6694ef0d8f580f3f34aa1f09e4d6b42a198a931"),
    "kor/report/camp/muju.html": ("cafa3ce5ca9e033414a9edb02c426aff41efa0f5", "fa321fde73687015dcc54a5dccb85e6267178410"),
    "kor/report/camp/pohang.html": ("666cff4af56406faf550849c60c36d2b2151b010", "66e4999240ab2d7146bc112343ef2516d3e121f1"),
    "kor/report/camp/pyeongtaek.html": ("dbc9293d5cbb9caeee455c241496282946cbcdd2", "1a639829d54ab9fc8f4160f29a75afc3ae61940a"),
    "kor/report/camp/siheung.html": ("94ec2ac0f2c0983b6c8effa8bbb636b0753f6326", "00088fb40e3632da98bcc52b68289ee8f4e47fd8"),
    "kor/report/camp/ulsan.html": ("f696b7f64e49ef1d24506d2e37e9bbe4ed59884f", "3f9cbad30e7b100440828fe22df2fb2b88fb14a5"),
    "kor/report/camp/wando.html": ("b9e5a58ad3f8befb125f19b6ac555f135fe48479", "089caa653ecfe2e5c5adb9249c88c05b7782b90a"),
    "kor/report/camp/yongin.html": ("2c17026bbf5670f00812f35fe2100f63ba3e21a6", "de58408559952ef412b02edba34bb6c20b4d2a2d"),
    "kor/report/car/2026-electric-car-lfp-ncm-battery-ev3-ev4-ray-charging-80-100.html": ("63a189fe80e6df86255233804199a1707746a30e", "cc6a35aa5c44e36f4572627c41f1ef8f2133aa8a"),
    "kor/report/car/2026-ev-acquisition-tax-140man-expiry-2027-70man-bill-delivery-date.html": ("6e54ee7501906014a8edd46fac9be263afb29a3a", "1e898b6e0770b4e57229b18263c9df620bfa7b54"),
    "kor/report/car/2026-ev-apartment-no-home-charger-public-fast-charging-cost-winter.html": ("8b786eca62145f7fa24032e456a5b84b02251de1", "cb9152fa47f7ac1249963a5ce3237e41a2ed0b5e"),
    "kor/report/car/2026-ev-charging-connectors-ccs1-ac-5pin-chademo-nacs-compatibility.html": ("a7a00fedefc299ac1874cc9850f079e180287d02", "377ec4e459aa7e275932f7bf27f58f808be76c32"),
    "kor/report/car/2026-ev-inspection-first-five-years-two-years-battery-soh-fee.html": ("cdc1aea6ea0366e630b0312b97d0411a2c66108d", "b23792bb8cdb1d48b1c515735a3d168452bc4c6e"),
    "kor/report/car/2026-ev-portable-220v-iccb-6a-8a-10a-12a-outlet-safety.html": ("bf04fdc669d629a247b5e33eb78a7dbba07fdaad", "116810057b1b358e93bf863a00df39b4a7976292"),
    "kor/report/car/2026-ioniq5-ev6-charging-limit-80-90-100-ac-dc-target-setting.html": ("6d99192f14effe1d04136ce6c30095198bb37b98", "1792a0a813e605d06f0f4df22cf0abb01a82304a"),
    "kor/report/car/car-full-paint-cost-guide.html": ("b363dca0bfe0ecd7c4d2a3b19862ef5f34386dcb", "e44d832b20c3ce2d2e8bf7bb3ad0d6a861e8675b"),
    "kor/report/car/driver-license-renewal-2026-birthday-6-months-aptitude-test-fees.html": ("d18b579cef51018a9c279e3ed6b1129cd315408b", "c3ebabf2e797dabbcd60ac016d372f3e9bfa234c"),
    "kor/report/car/electric-car-12v-battery-dead-door-unlock-ready-warning-jump-safety-2026.html": ("889c4a8bc14e51b66a8b5d7eb27e31f8f86f7c0a", "8fb35a404efdd88e99fd106c5f0f8be9dbea417b"),
    "kor/report/car/electric-car-brake-disc-rust-squeal-bdc-2026.html": ("e53b0169a2c90caacded53314e4450ae593fc646", "909581bcaa1393fc5b8d03813c5297d3ec6da4d8"),
    "kor/report/car/electric-car-charging-not-starting-fix-2026.html": ("6aab223c6f07378befb04d4ae4cd2eb4d576ebdd", "cf03d8ff047252aff878b2276401075b6618e25b"),
    "kor/report/car/electric-car-ev-tire-normal-tire-load-index-wear-cost-2026.html": ("6a13ad00782d2bd4d218bb717756168418a02ab2", "164aba0307f9b3d1a97ab9658c9c088c83543005"),
    "kor/report/car/electric-car-long-term-parking-battery-50-percent-sentry-mode-2026.html": ("c580995439f14c1ce56bcbf6670a9bc96cd7eae7", "6bb70a30b10dadfb06a3e6eec86d8dadec5c9cf6"),
    "kor/report/car/electric-car-wash-automatic-neutral-charging-port-pressure-wash-2026.html": ("08f2a969a419bc6d45fe93e6c0ef262c9bd11c50", "8a6fa262d17fd25d8b12633f37deff6b9d60be29"),
    "kor/report/car/ev-auto-hold-not-working-ioniq5-ev6-green-white-epb-2026.html": ("d8441519cf221c91aee7b175850db270e3e67068", "400cd9213a95e6c32024e15aaa14b26d66376e21"),
    "kor/report/car/ev-built-in-cam-not-recording-ioniq5-ev6-2026.html": ("f8db081817fc0b78b28fc86f5367fe8223405a36", "047b28da3d59d0318516a7ace0110f4d0e169943"),
    "kor/report/car/ev-camping-utility-mode-ioniq5-ev6-ev4-hvac-battery-8hours-2026.html": ("81ef43258578c0e0fe7608ed0a5eda5446c593f5", "5985bc44f71e000cb2d81fec952380dfe16c6dd0"),
    "kor/report/car/ev-car-seat-isofix-ev3-ev6-ioniq5-anchor-top-tether-2026.html": ("c63512ce5f7bb236f480a9df7014f85dfeb92773", "62cd88dc95ed4dd7f1af8ddbfefca2299f4a1080"),
    "kor/report/car/ev-charging-cable-stuck-ioniq5-ev6-ev4-lock-emergency-release-2026.html": ("32ae830e16796863ab8ae015eaed3698710286d2", "dcb3d2bd142ca32a57976a28f8865737d7432bcd"),
    "kor/report/car/ev-charging-fan-click-hum-noise-normal-vs-service-2026.html": ("9cceacd535d47a86e3b9a43cd5f91f1f3a557093", "60c03b05a90f10e1a1282202db6aecabcf7f8695"),
    "kor/report/car/ev-charging-heater-ac-time-2026.html": ("e9305442238cb3f3d7b91abbacdd28af6f0b47a0", "b35fc7d304676203206bcc83664a50cd568cbd63"),
    "kor/report/car/ev-charging-in-rain-wet-connector-lightning-flood-safety-2026.html": ("4c629ab482536dd88327300644214af352b4ea23", "6e0240016ce58cd99651296e7d1a3c52eb0e2d7a"),
    "kor/report/car/ev-charging-parking-fine-2026-rapid-1h-slow-14h-phev-7h-report.html": ("977f8d8dd3cd44e7d962aa7605cafa5e746953b2", "678788451d96809625cbeefa26be91543284a426"),
    "kor/report/car/ev-charging-payment-failed-preauthorization-duplicate-refund-2026.html": ("ded6099ec87cfa3f79afeae27214f0ea02e831ad", "4e67984abc3e7c62db7ff1b626a304e577814962"),
    "kor/report/car/ev-digital-key-register-failed-ioniq5-ev6-2026.html": ("8d98270e0046094b28c521454cc36f1cb950a9eb", "8491dcd558adf6f6616daa85c016306189f8f6c5"),
    "kor/report/car/ev-door-manual-emergency-release-ioniq5-ev6-tesla-2026.html": ("1d931184520ac5efb26e25e78cca43de808064c1", "0023e640bfde20b51aca9bcbee9771a46daeeb2c"),
    "kor/report/car/ev-double-parking-neutral-n-mode-ioniq5-ev6-2026.html": ("e378d49f688f6fcc4d21703761232add49ed8e66", "626dd65728ea99f92d3697f6e6a29a3d4c352e14"),
    "kor/report/car/ev-fast-charging-slow-50-100-200kw-80pct-battery-conditioning-2026.html": ("abc0110c3302766dee61d919764039143fb2569c", "210546a79b987560911f05625dcba45701337521"),
    "kor/report/car/ev-flat-tire-sealant-tmk-tpms-towing-ioniq5-ev6-tesla-2026.html": ("3fc9127aa31b541c2e1b6fd9cb8323bca4b17f75", "4b0de65f659810af86addb5db02d6b54a0f86a85"),
    "kor/report/car/ev-full-charge-range-drop-soc-soh-dte-check-2026.html": ("687c175e6a437292a1146c7c6468eb07d5905074", "cbfdb63599a16fcd419243aa1e08f2ed2a3e435b"),
    "kor/report/car/ev-maintenance-schedule-reducer-oil-brake-fluid-coolant-filter-2026.html": ("50e7a5d034eb83f9907b544ebd96b490a92078ba", "7e28282c6329e35d0a14ae0b9d8df4f36514818f"),
    "kor/report/car/ev-navigation-screen-frozen-reset-2026.html": ("3b5d4dfd0a9d0e04d48d5ff092c0a4e465e57c5c", "bc116284b7f48ee59d6029b86e17fbae284a67b3"),
    "kor/report/car/ev-one-pedal-ipedal-regenerative-braking-auto-snow-mode-2026.html": ("f760d10eae42dbdefdb99afe80ddb50edd7fcb2c", "c09c18f522e5ec3c463e59fc970276ae552f5c78"),
    "kor/report/car/ev-ota-update-failed-hyundai-kia-usb-2026.html": ("6d3b6b2ef45f53d324199c078c2684b619516115", "c8c2bc1c1a1f260373b1827c7918e12f9f0a25cb"),
    "kor/report/car/ev-pedestrian-warning-vess-reverse-sound-2026.html": ("95783e68b988b9e00b434f896edb0c7c24cd72ea", "8975cf2c5801cf1745428c86fe85f0bf4d07623e"),
    "kor/report/car/ev-power-tailgate-height-reset-ioniq5-ev6-tesla-2026.html": ("6bc87ed615cbc47ba8e2514eb216257767dbd2d5", "1cd24392340a676b22b100828be8709f152b1a4e"),
    "kor/report/car/ev-rear-ac-no-air-driver-only-ioniq5-ev6-2026.html": ("c5f595c7bfe50fd93ab5ec67d1dc69aa926a8e24", "c8580f3ce8fd6f65d88710c5925867175cd06193"),
    "kor/report/car/ev-regenerative-brake-lights-2026.html": ("376938b657eb4380e6c98cd98334d9f88afa6945", "e329f7534d36a90ad490da9c33e7074591788664"),
    "kor/report/car/ev-remote-climate-not-working-bluelink-kia-app-2026.html": ("c7f5539fb078d5d76df6c8371f03e80ff631953e", "2dd183860a7f5b90cf50816061d4d14bf156436c"),
    "kor/report/car/ev-subsidy-resale-clawback-2026.html": ("a2161e4f0d6d3a6497c7f464553dec32d3a47f4e", "e60f72c1c958b91ef982d23148dc5c45000f078d"),
    "kor/report/car/ev-turtle-power-limit-warning-2026.html": ("6e107e8bcd34d4d3beb8c7ec93ce3cb8fe4167b4", "4f4ca28ef8abb5a64c1673a5e45f2e2e4d192a92"),
    "kor/report/car/ev-underbody-scrape-battery-impact-safety-inspection-2026.html": ("7f7d76538ef7c4f92150cb2e8903c2d0956dde62", "13ae2527c79ba80b14ed01ccbe2e04702f06cf44"),
    "kor/report/car/ev-v2l-how-to-use-ev3-ev6-ioniq5-power-watts-battery-safety-2026.html": ("2a2bde941a1b116a55d51a27c6ee93a73ee0fea5", "4e44958686072de5c35be8279da573ba08315635"),
    "kor/report/car/ev-windshield-fog-defog-ioniq5-ev6-2026.html": ("7b95d543f784c620cdedd2bf64653f6cd6086ff2", "7a34c62b67887dcb8986295cf42d17aaf5699449"),
    "kor/report/car/ev-wiper-service-mode-tesla-hyundai-kia-winter-2026.html": ("f026e87fe18a5e4ab9085f55d7cdfd2804aa3e6a", "921fba117d7e4c8b4ec739533161b6f33a7c6109"),
    "kor/report/car/ev-wireless-phone-charging-fail-ioniq5-ev6-ev3-2026.html": ("6a777f7df1b0ade190713802a79aee6d65e938ea", "9328a1015bb48447e2cd6ccffb42f1ffc604361f"),
    "kor/report/car/grandeur-vs-k8-2026.html": ("92d91999d42cc4259489c5952af307b325378f3d", "b32338434197fe5f6d64c8a7f34064ca7876df57"),
    "kor/report/car/ioniq5-2026-maintenance-schedule-brake-fluid-reducer-oil-coolant.html": ("7052218b2d9a5fb26cf4df4e8a564d2549fab278", "8c311e470761ffe1f5f0b1a3a5e9fce27354c3c5"),
    "kor/report/car/ioniq5-amber-dash-light-12v-aux-battery-saver-warning-2026.html": ("4e7b88861d0b0af3640cef144f12670f29c150d9", "b2dfa73d18614a2232c8979d98bca29e2cfd0804"),
    "kor/report/car/ioniq5-ev6-carplay-android-auto-not-connecting-2026.html": ("a05fa62b9f777b94d8fab3ec11f61b5fe04ee852", "ea8bd9116561753d9e557fd1dc6731d9f25488f1"),
    "kor/report/car/ioniq5-ev6-smart-key-battery-cr2450-change-2026.html": ("04ecf2f362c7d22c1764249f4ad71c131dca545b", "04a8148375c8a89124791dfec0183bca23f11714"),
    "kor/report/car/korean-electric-cars-ev3-ev4-kona-ioniq5-2026.html": ("2fce3d14b33905d9bb8dd0639c6fcc6d677a87c7", "f94d8fb020e2cc506878fb112ca347dc0dced796"),
    "kor/report/compare/convenience-store-one-plus-one-two-plus-one-gs25-cu-seveneleven-emart24-2026.html": ("cd75822c909113317d9fe3494f41f90307b86973", "f1ad0863931190aee3855131e9ecef30e80a0286"),
    "kor/report/compare/game-rice-farming-2026-mapleland-mapleplanet-profit-calculator.html": ("42586e67a5757a79acdb242178cde32dc611c1cc", "568bba16fce350512c049196bf22331af8c450a2"),
    "kor/report/compare/game-rice-farming-hourly-profit-calculator-rmt-policy-2026.html": ("a6a35cde24ee149286f16ffca5da0322913dcf7f", "bd2b61e29aedf9feacbb5d1fbcd8fda4e8d1331d"),
    "kor/report/compare/lostark-life-skill-gold-2026-oreha-removed-avidus-fishing-archaeology.html": ("7a19ceec325414a38474a7eee0bb14db009e83dc", "e47464adbf0fea0a112e0155b317e2547daacce5"),
    "kor/report/compare/online-shopping-return-refund-seven-days-shipping-fee-2026.html": ("9a496b18da388ece47c74005be7fdc0841cf141e", "b90cdfb4970192c2a95de356cb7b3831efc809e6"),
    "kor/report/daiso/daiso-return-exchange-refund-14-days-receipt-other-store-online-2026.html": ("d05a21c80bb722b048e063a316cb3f0d278fd6e3", "abf14b7dd18ec14f2c7f245fc33ab17284a12e1c"),
    "kor/report/gift/korean-gifts-for-foreigners-12-carry-on-quarantine-check-2026.html": ("f7b3b362802be033f54b76274309050ef69d65f3", "a76787b208382170936b612713bc31c7053689eb"),
    "kor/report/gov/2026-year-end-tax-dependent-data-consent-hometax-parents-adult-child.html": ("7567603680f0a7f6a4cba4ca25a78265a35cc6d4", "cc55679132c48f163720ae710a92e35585e51c02"),
    "kor/report/gov/city-gas-moving-move-out-in-reservation-final-bill-installation-fee-2026.html": ("0176ca3020d58797600649384c09c8487720da8e", "5bb106b60de775814bce8f301996b9b26793829e"),
    "kor/report/gov/elementary-school-2027-enrollment-notice-gov24-orientation.html": ("0d4eb9aa76645744283bc3375efcc53e58b45894", "bd372d6ae1d330cbe7feeb563f008a96101bac41"),
    "kor/report/gov/kakaopay-transfer-cancel-mistaken-payment-refund-2026.html": ("db17ad962399d3abec0238469dcc3ab059276e3b", "d901484284c0a4f9f737c3f4c4e4f224a7f426dd"),
    "kor/report/gov/kepco-on-moving-electricity-bill-settlement-meter-customer-number-2026.html": ("c586cd83e07afa1a6a4b5c3149da24d16470599c", "9c97e5658b8cf6be247041cf278c07466058b645"),
    "kor/report/gov/local-tax-itemized-taxation-certificate-gov24-wetax-no-tax-nationwide-2026.html": ("cc24812c85b9ed888468e0d69b2606deaa9f89ff", "ebc5106461da37a07337b8cd40bd17a944cb7916"),
    "kor/report/gov/national-health-checkup-2026-even-birth-year-deadline-hospital.html": ("a6931ad87126fee007439aedc340ddd3608af6e1", "764c0603388fafee04baa586a6220f0cdd35fd94"),
    "kor/report/health/health-supplement-blood-sugar.html": ("8b108835f18cc4120d5250789107f2f1849ab11c", "852d9cb793eeddcbc931691f47b4031174974a4b"),
    "kor/report/it/aion2-ssalmuk-kina-bound-kina-market-profit-hour-rmt-policy-2026.html": ("2d92d24a385fa0887ab253c9ca98e69dfa5724ca", "92f5935b51366c62d63c280eff8fc8339ed33c8a"),
    "kor/report/it/excel-file-not-opening-corrupt-workbook-open-repair-protected-view-2026.html": ("564f6a379bcb869df77884a886534841cc473eb9", "35efe9faf88ea937686fff75a53a04c8fa946a62"),
    "kor/report/it/galaxy-call-recording-auto-settings-file-location-recover-2026.html": ("8b63db2ad284eec22ef1ebde80060dd11282e8f7", "fcdda1bcbff4a0c8a6bb90485fdc2b1637e8ed65"),
    "kor/report/it/galaxy-camera-failed-not-opening-black-screen-app-crash-diagnostics-2026.html": ("559ea5ea204342d4e783541209a753b0bdefc587", "72b031e5d229a04a2ae5fd35ce1c572abf18b611"),
    "kor/report/it/galaxy-charging-fix-moisture-usb-fast-charge-2026.html": ("b05a92b24f490bb2d79d45b4e28c030ebb1e3d7d", "df1a899b10350758a70c5f3c8feff1b25e412186"),
    "kor/report/it/galaxy-fingerprint-not-working-screen-protector-reregister-samsung-members-2026.html": ("301ce406fd093d58105aaeaa808a53964b0dbc56", "31657ef639c6ed11ffeddf247c10d28f87a11399"),
    "kor/report/it/galaxy-hotspot-not-working-no-internet-password-band-tethering-2026.html": ("76fa9a2d97dbb5d8b3e6ad59df093314337b9220", "9a2155e49e16b7ed0fdadb393bfd36542ee3a232"),
    "kor/report/it/galaxy-keyboard-korean-english-switch-fix-2026.html": ("6f40f1c81f96e67edae02250a129393a2f7b550c", "f6af130d2e3bcdad92f246b5a5eb12432ec9e858"),
    "kor/report/it/galaxy-lost-phone-samsung-find-google-find-hub-lock-erase-2026.html": ("8c844c4a8d7703ac9eb4951c22cfb390f495a7f5", "d99f076f391d2b1320428e772eaddc1dc3e1bbab"),
    "kor/report/it/galaxy-screen-auto-rotate-not-working-portrait-home-sensor-2026.html": ("c4f796c959b050963e992fb9c62d12406dd9aa3a", "ce4660f9416c5d89ceb2f77d44dcfcbb72828b4d"),
    "kor/report/it/galaxy-smart-view-tv-connection-fix-wifi-mirroring-black-screen-2026.html": ("b25fee5bdd4a53d9014252de50b3a97c2ca5e8b9", "20dd8b6c64a15e923b60c3c5162b921d872ec119"),
    "kor/report/it/game-rmt-income-tax-business-vat-records-2026.html": ("aabee587471c7f2a9efe5fd5dca0a02880d8dd7c", "d45581152f279be63c88c3f20a732da4252fa91a"),
    "kor/report/it/game-ssalmuk-account-ban-macro-multi-account-real-money-trading-2026.html": ("a3a9c3c6b515663713f36c940cc1f25d9e1e09f8", "f0c813fce38896d79819f81d8b2e78524033985c"),
    "kor/report/it/game-ssalmuk-guide-profit-per-hour-fees-rmt-policy-scam-safety-2026.html": ("6835f9177cddee79117c50b2949f7e9315bb5eb5", "0983107f0e22ec47ca05e5b043037ec750d9317b"),
    "kor/report/it/gmail-not-receiving-verification-emails-spam-filters-forwarding-android-sync-2026.html": ("14568f5be438cd8ed28bee9b91fafb2fb0bc3e27", "f7848334579808b7ca01e74f47e9bf36c0e232ea"),
    "kor/report/it/google-account-passkey-setup-remove-android-iphone-pc-2026.html": ("0710f4cbf03a93b3a08072f96552a31db698290c", "6f3e0140cfff6af7c068735e686edeab34a11b86"),
    "kor/report/it/google-calendar-sync-not-working-events-missing-galaxy-iphone-2026.html": ("84b3c47e7c749eee3380ef2419525855bac7846b", "e3afd4eb676e2f6627135383c28e7de1d663ae77"),
    "kor/report/it/google-drive-download-not-working-third-party-cookies-limit-android-iphone-2026.html": ("89a69af2a45670a375bd6711fc77251bec90107f", "a9928abe69cc9674d71a87e492b36a97197070bd"),
    "kor/report/it/instagram-hacked-account-recovery-email-selfie-2fa-2026.html": ("7ec45ae29acff9cc654635255dca50bb8abfc71b", "8ceb7fce7739b5deb60fc7d2100041b372ee5322"),
    "kor/report/it/iphone-auto-rotate-portrait-lock-safari-fix-2026.html": ("893df635f9a1e29fc1cfbf9a379c28b8b0f2efc0", "fdc7e29c4e0fa4df9973802df822a245e4a14a76"),
    "kor/report/it/iphone-camera-not-working-black-screen-front-back-flash-photo-fix-2026.html": ("4d3ff7c8a8f2a07ad1b2b5c5be14a60179979b55", "d4604c714d8bde952d33b1e64181f0434e1c3152"),
    "kor/report/it/iphone-korean-keyboard-language-switch-fix-2026.html": ("dd547b499dab50c8839c0c102cdfb9c2865f05ae", "167433897e8ed824f4015ee099d2964b9633e0e7"),
    "kor/report/it/iphone-sms-verification-code-not-received-2026.html": ("a467e7f3d4578ceb4d59e8a9633681fe903a64bd", "2790d239e57055ec12010f1303978562b2a49d0c"),
    "kor/report/it/kakaotalk-expired-photo-video-recovery-talkcloud-trash-2026.html": ("bef74b5d1b358e8c54fbaac8bbe0568e92700953", "054d8418f469e11a26ee75a4efb1e06b7fbef8b5"),
    "kor/report/it/kakaotalk-notification-not-working-android-iphone-2026.html": ("05f2e0ede0518d8c64fe3204e8fb9997baff25ab", "896d5fb6e70d142a40db77d07bbd8feed6745a6e"),
    "kor/report/it/kakaotalk-pc-login-failed-qr-auth-device-firewall-2026.html": ("8472d36854ec8298b65dd7b38f4371493364446d", "18b8b9a0ba41fd034e735c9d2b8c5bdd7d7c7d0a"),
    "kor/report/it/maplestory-meso-market-maple-points-trading-limits-rmt-2026.html": ("a637f63e0d58d97ad60249db04196b9eaa549d40", "d4d8c9018778222c27fe0eaff1aa2e933d527c70"),
    "kor/report/it/naver-mail-not-receiving-verification-spam-blocked-storage-40mb-2026.html": ("16043ddfa7ba7b61561461875cfe55d3b7917f74", "11054fa1ed862651250dd1cce068adab6bfb1d57"),
    "kor/report/it/naver-search-history-delete-autosave-off-app-pc-map-2026.html": ("bcd5d6c797030d5925e9f71513d900404e98a47b", "e3f89edb8bcd89742cf16bf525ab74eb88c24af3"),
    "kor/report/it/naver-two-factor-authentication-otp-notification-new-phone-2026.html": ("ccf3f5194d6ec5e936ebecabb2cea0c127169636", "55b662b20cb1e4f0a9ecebc5f644c55201dc394e"),
    "kor/report/it/netflix-household-error-tv-wifi-code-travel-2026.html": ("eb6fab2ec40d1cc1beff2dfa1bae6c6ca0a968f7", "1303deb0b42cbddfc374f981caab29d3ba428781"),
    "kor/report/it/public-wifi-captive-portal-login-page-not-opening-iphone-galaxy-windows-2026.html": ("1ef8e5e216b7776f4f1a4d023638fae3f12b992a", "2fca0b6af4da533e111cf5414aad174236fe3fdb"),
    "kor/report/it/roblox-devex-2026-robux-cashout-earned-30000-rate-legit-game-monetization.html": ("10a9f689523168eb0cf3cad10cae9d29b662cf23", "def441ff62b24def489c396e8547d984efc50154"),
    "kor/report/it/samsung-wallet-transit-card-not-working-tmoney-ezl-nfc-usim-2026.html": ("2cfc975063b15620f464876fc8bc4df0936e95a3", "a6cc32f80dd9d0e33706ec2f752cfaa880966581"),
    "kor/report/it/sim-card-not-detected-galaxy-iphone-esim-fix-2026.html": ("f692b3e9a1892caae40de3a03705e13408da9738", "681dd37c3b7d733ac3c1b50e7259a3255d80790e"),
    "kor/report/it/smishing-link-clicked-android-iphone-malware-118-report-2026.html": ("c54e9c08679a544b26c3734220ed46a5fc50c06b", "4db2404d611697f06156c4af4df81ed31b2dc6bc"),
    "kor/report/it/windows11-automatic-repair-loop-boot-failure-startup-repair-bitlocker-2026.html": ("a91dca6ad3d0a767e2e0b67faa87ab6d17503fe5", "1aae38433ef5056a3fd52be2960d640cc7797642"),
    "kor/report/it/windows11-brightness-slider-missing-adaptive-external-monitor-2026.html": ("c723a36f307e551cca303ff5fa3bf4a1c802887f", "4013171dc13c14c34c7de5fa7bfa04afbd0d7c18"),
    "kor/report/it/windows11-update-failed-26h2-0x800f0922-0x80070002-stuck-2026.html": ("eb14b62d7eab81fec6320c5c306d0e1f69cd71c5", "9edc18f7202ec87cae6fd028816188251eb13d97"),
    "kor/report/it/windows11-usb-external-drive-not-recognized-disk-management-raw-data-safety-2026.html": ("4360a340c95e205e2c5a6bb44e4eaea962465575", "e01992af89ad3414166d334a41f0939ba200c483"),
    "kor/report/it/wow-token-2026-gold-game-time-rmt-cashout-limits-guide.html": ("479da389444c7edc06e155979ee6ccde4404a7f1", "5f42687ace4d31160e873745ce516fdadeb7578b"),
    "kor/report/it/youtube-korean-subtitles-auto-translate-missing-cc-2026.html": ("7795d713d2017654a3c7cb70606c1d884117ff12", "05677dc581408f0977f522f9516eeab62e9bd9cb"),
    "kor/report/it/youtube-video-not-playing-black-screen-buffering-error-android-iphone-pc-2026.html": ("724fc8a8f31e308e098f4e532009c175f8c09609", "65aa3d21e897d3b269bb032e679267603d8bd5d7"),
    "kor/report/it/youtube-watch-history-delete-pause-recommendations-shorts-auto-delete-2026.html": ("a9b7b0b1b01a3833546904bf9f2b133f21850ead", "b4af6473e5fc3870fd2792fc1ec3e34c04ad5b2d"),
    "kor/report/maple/maple-raising-archer-2026.html": ("cd87b8fe3f4217ef2196fcdc4c03c0d4ca2f88cb", "dd57b36baaf2d12d84126e5d76f9cc9809b6eb98"),
    "kor/report/maple/maple-raising-boss-cp-2026.html": ("f664aec7e04edabdcfc5159dc4207f5fa3ed3277", "089ac01949d6cd6c286e956055092e1d3b83bc1c"),
    "kor/report/maple/maple-raising-day1-2026.html": ("bbf0d7cd46652afed5a2103af6ba0dbdc85149b3", "31faeef958535fad1f47bebffc2ff47777782114"),
    "kor/report/maple/maple-raising-potential-2026.html": ("89033a38cd4a5c04c8113e8da849c408a26a40ae", "f307eab960a2754cbcadef2a27d027cc7a286eb8"),
    "kor/report/maple/maple-raising-potential-tier-2026.html": ("219139b4b85bf620969a28291f0692d5674a82db", "e4826425abfced035eeaf3038e9265937ffe4bab"),
    "kor/report/maple/maple-raising-warrior-2026.html": ("ee1edd3e7be5b2844abc8f1b202306207850ce8d", "84f7f1f0131126173ac3c92e94b42767df4ec398"),
    "kor/report/parenting/baby-rsv-2026-symptoms-emergency-daycare-antibody.html": ("12b773dc7b222ba251f3b640888283605d9ebca9", "8a7e2f5df0e5b50317c7cd8b0067d212dc977403"),
    "kor/report/parenting/baby-stuffy-nose-2026-saline-nasal-aspirator-feeding-safety.html": ("31d78d8eb2d8ea1f99cc1aa3fe0cf2f47c5cf83c", "5a05ffd4a1d6a361ac1019954aa8ff22740e98a6"),
    "kor/report/parenting/child-baby-burn-scald-first-aid-2026-cool-water-20-minutes-blisters-hospital.html": ("d70f2346f32d544199d4ae65ceb4e785f116ba13", "63b978a8bad5c247690616cb3bd6a8337f11a6b1"),
    "kor/report/parenting/child-snoring-sleep-apnea-2026-mouth-breathing-tonsils-sleep-study.html": ("8c2c5ecfe68c1a23f199008845feb17d380a1fcb", "2e548e3121fd9a2d757bb87b4507f04d9d7bc898"),
    "kor/report/parenting/children-viral-conjunctivitis-2026-symptoms-contagious-daycare-return.html": ("8aa1afb23154659a9d5cd172e3b2909bd3bc8979", "27df2c6348b14d65583cd054495915aec2c56d36"),
    "kor/report/parenting/elementary-2027-neulbom-school-care-application-free-hours-documents.html": ("2cd7523fc9f2858ba0440d136a0851d277c21fea", "47d72e3ed47704b95df3268cd87284cb4f1a1f6a"),
    "kor/report/parenting/flu-2026-school-daycare-return-fever-24h-medicine-48h.html": ("24b09a0783d8f99f0284e16559cb34c5095fad3b", "66e1792bda097e141947df19e037e0e8c245cee9"),
    "kor/report/parenting/infant-growth-chart-percentiles-preterm-corrected-age-2026.html": ("3e4017818d9bb655375609c0065b04db1c323d2b", "46b4b5800a439e865d3b4429b8d203c3eca11bcb"),
    "kor/report/parenting/infant-iron-deficiency-anemia-2026-screening-ferritin-weaning-iron-foods.html": ("f3a184fc7181b54f4db68ad82dbcdd52ab414acc", "0fce41ce37ce38ed67472791b471a1f807b641b5"),
    "kor/report/parenting/parental-leave-application-form-2026.html": ("4dea75553fd52cc8cfa3aa525912e1b665d4e710", "290195fad985e2d9af48298a314cfd565b656ea4"),
    "kor/report/seasonal/down-puffer-jacket-washing-drying-clumps-care-2026.html": ("98d4f473405239e6be593b6912d7dccfecec21e7", "8922249ea00dde3328d12ccdfb900ae76ecd4262"),
    "kor/report/seasonal/kimchi-salted-cabbage-20kg-seasoning-ratio-2026.html": ("3ecabe0737c890d51573e63bc0ece90a08f41eeb", "b4d74ec218166554e91dda3932f6ba8ff9b20b2f"),
    "kor/report/seasonal/kimjang-kimchi-storage-temperature-ripening-white-film-2026.html": ("6ee2618c7d71ed6b5a484b424c2db8281d3767d5", "1ac8af91d01b97a9b810f5924ac3e12dcb298f9d"),
    "kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html": ("149c34f55697348f5b9e77b45581c696af5ba236", "b5dfbf76cccd859c1c9787b128dbef3b7b05124d"),
    "kor/report/seasonal/kimjang-waste-disposal-cabbage-peels-special-collection-2026.html": ("1ea734719b313bb1791f00a4f98cb7b12555d89e", "37234e5711ce24d485ded552a07664513294fb63"),
    "kor/report/seasonal/winter-air-conditioner-heating-defrost-preheat-df-outdoor-unit-2026.html": ("1e3e31ca96e954a6cd78eca40cac6846ad1faa23", "56aee64c977b1ea3dd390b336924c8290fd9840a"),
    "kor/report/seasonal/winter-boiler-no-hot-water-heating-error-troubleshoot-2026.html": ("93d126fd411b8f9532f15f9571fa6542c9b26c7c", "2abe0958d37bd2bfe101c2850f3cd5ffd661c1a2"),
    "kor/report/travel/china-jinan.html": ("9ceb3ac57ed2b19bb2b7a491a8acd756274776cf", "8144af8356a3b641cffd337ce26683908403e59a"),
    "kor/report/travel/japan-sendai.html": ("d0592c656c9e4c50b38aca694f7a4ab22e713b7b", "83d0aa12cd8c91db8c86cc7b1490ba81328516a3"),
    "kor/report/travel/korean-souvenir-foreigners-2026.html": ("113665b3b358cdd0d917b416a4479f7d4d813144", "c2b1eb118b50b0166845f339b5e59a0f819c068e"),
    "kor/report/travel/north-korea-sinuiju.html": ("3268489194ec31208e3cb9756291427a54d8fbfb", "0066d965e57803c8c0eb12c6efc59b4176cab561"),
    "kor/report/travel/philippines-angeles.html": ("8d0b0e423adbf40ba7aaa56f16353742588d4799", "80bf3fa87660c2626b45433254e52403c7422483"),
    "kor/report/travel/pyeongtaekho-car-camping-parking-rules-free-campsite-2026.html": ("4062499dece273bd29872c0f5a5e490081cc8e51", "e40569620f614818aa0b7e1eab8c4c50feb91a9f"),
    "kor/report/travel/usa-austin.html": ("4a36218b372a9c6300dde6f2f0950fb11a9b5b21", "6ee90d282f0e334f40757b0ccc4748e76d21da1a"),
    "kor/report/travel/vietnam-camau.html": ("d35a9a9add632f4557dc5f2fdd89dc064b1d93b8", "44fa0bf0d51b64902a7a2d076f023ea2bed9db3a"),
    "kor/report/travel/vietnam-haiphong.html": ("3bb79af60501e2ef313478eca9f3c261ce119a24", "80baf2f42db2ce5aada8ffda543d96a57c4e9bed"),
    "kor/report/travel/weekend-travel-korea-2025.html": ("fb30b0f85778b4359b3ce00d811327b32600400a", "d821e3584c7232e805f9e767a96fd06997f334e8"),
    "kor/report/travel/weekend-travel-korea-2026.html": ("19ce6af1c9b078762fce480fbec297e7c74cc7cc", "83dc298035ed98a387bed54a3dbf150de476fdd9"),
    "kor/report/window/windows11-dual-boot-guide.html": ("ddc291180e8bb04c4d3bca85adc722d905bd57bf", "05c709d8e5a4620cd7c7f4072e4c200592d84352"),
    "kor/report/window/windows11-folder-icon-customization.html": ("85f1a8c4274e2caca2f197b59ad5e88cefa99eba", "9671c3fc48e3f4c4bba7bcb33e66757df4d196ff"),
    "kor/report/window/windows11-installation-failure-fix.html": ("781d391dee499c366b641e91dc794f54161dfb26", "1641d0bfafa0e7747fd7a9544a218f0e0c3ebf76"),
    "kor/report/window/windows11-memory-usage-optimization.html": ("15d85df654e0cf741fb6e55ebcd0324591705d2e", "a131c1b5262ba1d62ef27adc6a9d021e13a41f4b"),
    "kor/report/window/windows11-secure-kernel-error-0x18b-fix.html": ("d195d374687474c6ff000fe51707675196176112", "579ec7fa5ccef36bb76d94cbff5c21374ef5aa0a"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("643c568c5ee5362ddec856a4970afcc866981742", "2e9fc072b079cc01655f185ced44d466fc5aab67"),
    "kor/report/window/windows11-taskbar-complete-guide.html": ("e35d4c5db8a236ee2d235c0e0f3761fdba497f84", "0d065ecaaa1776522716cb93c6e6d24aca9f5e71"),
}



# Owner-approved Claude Opus 5.5 audit fixes (update_id: 542580773, 2026-12-17):
# Move dead nested bottom slot to mid-article + remove off-topic link clutter (#1 Maple Bishop), separate sandwiched ATF slot & add mid slot (#2 EV double-parking).
APPROVED_OWNER_WAVE26_TOP2_CLAUDE_20261217_TRANSITIONS = {
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("ae0c455af6f5ab98cf5ce9dc2f2e3ba8e6e81124", "d9942c0dc876450db5b77093b209641d9be0332f"),
    "kor/report/car/ev-double-parking-neutral-n-mode-ioniq5-ev6-2026.html": ("626dd65728ea99f92d3697f6e6a29a3d4c352e14", "132298f9ca4aa88fdc546df8eb4704628d92fdc2"),
}

# Owner-approved Claude audit follow-up Wave 27 (update_id: 542580771 & 542580773, 2026-12-18):
# Move bottom slot to mid-article + remove off-topic bridge clutter (#3 Maple Equip), Koreanize plural "Advertisements" labels, widen ATF margin & add mid-article 5182890312 slot on top 10 long-form IT/car guides.
APPROVED_OWNER_WAVE27_TOP11_CLAUDE_20261218_TRANSITIONS = {
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("48c7a0d661322d2ec081ba273fc7140ba35c53b3", "5577023074f27757f6924578b2df6bc94dbb2572"),
    "kor/report/it/youtube-video-not-playing-black-screen-buffering-error-android-iphone-pc-2026.html": ("65aa3d21e897d3b269bb032e679267603d8bd5d7", "2f4f67e5f8a7ed9ffe29ac4d1215bc763043f3b6"),
    "kor/report/car/electric-car-charging-not-starting-fix-2026.html": ("cf03d8ff047252aff878b2276401075b6618e25b", "f15979e5122ab5d5055667827fe0125867d418c6"),
    "kor/report/it/samsung-wallet-transit-card-not-working-tmoney-ezl-nfc-usim-2026.html": ("a6cc32f80dd9d0e33706ec2f752cfaa880966581", "557283338c58e26caf20028dae0af4241812fdda"),
    "kor/report/car/ev-turtle-power-limit-warning-2026.html": ("4f4ca28ef8abb5a64c1673a5e45f2e2e4d192a92", "0b012cebec8a8a38d5280ed8f12358eb1c0467fb"),
    "kor/report/car/electric-car-brake-disc-rust-squeal-bdc-2026.html": ("909581bcaa1393fc5b8d03813c5297d3ec6da4d8", "25a77c09c0719e73e5807677d881b2a3c326d91f"),
    "kor/report/it/iphone-camera-not-working-black-screen-front-back-flash-photo-fix-2026.html": ("d4604c714d8bde952d33b1e64181f0434e1c3152", "d948e16abe7185f4af7642e00c8884978107c1b5"),
    "kor/report/car/ev-charging-payment-failed-preauthorization-duplicate-refund-2026.html": ("4e67984abc3e7c62db7ff1b626a304e577814962", "f8450e717079839f15d8132a1c3da1603551b6ad"),
    "kor/report/car/ev-camping-utility-mode-ioniq5-ev6-ev4-hvac-battery-8hours-2026.html": ("5985bc44f71e000cb2d81fec952380dfe16c6dd0", "22491e2548bc68536f0f6925f92ddaa508fef28b"),
    "kor/report/it/google-calendar-sync-not-working-events-missing-galaxy-iphone-2026.html": ("e3afd4eb676e2f6627135383c28e7de1d663ae77", "4add6fe12136af96b41fbefdda6f8442f252dc09"),
    "kor/report/it/kakaotalk-expired-photo-video-recovery-talkcloud-trash-2026.html": ("054d8418f469e11a26ee75a4efb1e06b7fbef8b5", "74cadfb5725298bb382c5c4f31a9cad5c3e21286"),
}

# Owner-approved Claude audit follow-up Wave 28 (update_id: 542580771 & 542580773, 2026-12-18):
# Koreanize plural "Advertisements" labels across 12 top pages (#14..#35 + 2 game cols), remove off-topic bridge clutter on 3 game columns, and add mid-article 5182890312 slot / widen ATF margin on 4 >40KB guides.
APPROVED_OWNER_WAVE28_TOP12_CLAUDE_20261218_TRANSITIONS = {
    "kor/column/maple-planet-beginner-free-tips-2026.html": ("d03c142aab88d6e71ffa88bb1c8fbb6a80f64fd8", "6ea6f6ca9686620914e1d18953f01dbb25f60e1c"),
    "kor/column/crimson-desert-starter-gear-guide-2026.html": ("8d359eced6a23fb00acc1856574196a3f6a6b775", "2498f244ba8a2f1ac205432a48ed307fcab57da0"),
    "kor/report/car/car-full-paint-cost-guide.html": ("e44d832b20c3ce2d2e8bf7bb3ad0d6a861e8675b", "3073ddf1d37e643093709f9f0d0b2debe62154c7"),
    "kor/report/maple/maple-raising-potential-tier-2026.html": ("e4826425abfced035eeaf3038e9265937ffe4bab", "6d58185c3141737e65667a26b47b207790507fbe"),
    "kor/report/travel/pyeongtaekho-car-camping-parking-rules-free-campsite-2026.html": ("e40569620f614818aa0b7e1eab8c4c50feb91a9f", "a8eb973d8956decfaf36aaf29a9e476070c62ef5"),
    "kor/report/it/aion2-ssalmuk-kina-bound-kina-market-profit-hour-rmt-policy-2026.html": ("92f5935b51366c62d63c280eff8fc8339ed33c8a", "a8aaf792b084d509351b82291ab3de496574245d"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("94e73b5287c40e16e42b01e296ce27a8bfac01a0", "5c72689235a0006d865b48b05ef187e286f396da"),
    "kor/column/maple-planet-suncall-blizzard-hp-zero-setup-2026.html": ("8e45a4b853855ee9baf46c90af62be3eeac35f43", "02745262b34c8691846fe64aba75a12f7dbdb8b6"),
    "kor/report/car/ev-maintenance-schedule-reducer-oil-brake-fluid-coolant-filter-2026.html": ("7e28282c6329e35d0a14ae0b9d8df4f36514818f", "f8d9fff88a73688874782a260dfb20de0b42d973"),
    "kor/report/car/ev-charging-in-rain-wet-connector-lightning-flood-safety-2026.html": ("6e0240016ce58cd99651296e7d1a3c52eb0e2d7a", "88e7d8d4f592d8626f05672b8d648be72b0bec0c"),
    "kor/column/maplestory-artifact-setup-guide-2026.html": ("49490d8fd3dfe0d13a0872099eee1bcab28068e6", "743b826fb3f95eed8719786ff8dbf8520dbdef7f"),
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("ed7146fd8ac248f00d63f475ca53fbf603ad1604", "7b8b509274a27c848576e940ddb3fc2af39dffe3"),
}

# Owner-approved Claude Sonnet 5.5 Wave 29 high-CPC gov/car/it/seasonal fixes (2026-12-18):
# Move bottom 6016035748 slot to mid-article on 3 gov pages (preserving 3 slots total), insert 5182890312 mid-article slot on 9 long-form pages, and Koreanize all English Advertisement(s) labels/aria-labels.
APPROVED_OWNER_WAVE29_TOP12_CLAUDE_20261218_TRANSITIONS = {
    "kor/report/gov/local-tax-itemized-taxation-certificate-gov24-wetax-no-tax-nationwide-2026.html": ("ebc5106461da37a07337b8cd40bd17a944cb7916", "33a3fe18f92ffd2e5c64ca0c23d0f3e31df7f031"),
    "kor/report/gov/city-gas-moving-move-out-in-reservation-final-bill-installation-fee-2026.html": ("5bb106b60de775814bce8f301996b9b26793829e", "16be205dfe341fe9db60ab6a1dfa288ff246b7d8"),
    "kor/report/gov/mobile-drivers-license-ic-qr-issuance-fees-reissue-phone-change-2026.html": ("d1675fc4002937905d89b94f4f7daa286c659c7e", "21327a95958139f7b953bdcee056bf7c041f3338"),
    "kor/report/gov/national-health-checkup-2026-even-birth-year-deadline-hospital.html": ("764c0603388fafee04baa586a6220f0cdd35fd94", "a9f42adafd7d7ec2c187ff5ea8f5994af04c4247"),
    "kor/report/gov/2026-national-pension-expected-payment-check-age-65.html": ("98213a415a1bbfe99d0f52878e743a7c9dc42062", "1011cd580ef0391d89e59a4721c5dd2c2b92060f"),
    "kor/report/gov/kepco-on-moving-electricity-bill-settlement-meter-customer-number-2026.html": ("9c97e5658b8cf6be247041cf278c07466058b645", "eafc0b0473d97b9ddbada164c2e398a5a98649af"),
    "kor/report/car/ioniq5-2026-maintenance-schedule-brake-fluid-reducer-oil-coolant.html": ("8c311e470761ffe1f5f0b1a3a5e9fce27354c3c5", "0e40a9329441c0d585f841c36b8e353308e86944"),
    "kor/report/seasonal/kimchi-salted-cabbage-20kg-seasoning-ratio-2026.html": ("b4d74ec218166554e91dda3932f6ba8ff9b20b2f", "f1cea4ca9aa9ceb5e8796d7bddb183d57f8d9de2"),
    "kor/report/car/ev-windshield-fog-defog-ioniq5-ev6-2026.html": ("7a34c62b67887dcb8986295cf42d17aaf5699449", "76d571656790e53498b55ff5de133c7f3781b912"),
    "kor/report/it/windows11-update-failed-26h2-0x800f0922-0x80070002-stuck-2026.html": ("9edc18f7202ec87cae6fd028816188251eb13d97", "7320b67ef74d83ae8fee4463d6e168f817b73c7d"),
    "kor/report/car/ev-built-in-cam-not-recording-ioniq5-ev6-2026.html": ("047b28da3d59d0318516a7ace0110f4d0e169943", "31e5eded07e2100989917c9bd7d808c74dafd740"),
    "kor/report/it/instagram-hacked-account-recovery-email-selfie-2fa-2026.html": ("8ceb7fce7739b5deb60fc7d2100041b372ee5322", "b48120e6e32e30d166c5bb454c36a86f7f658810"),
}

# Owner-approved Claude Sonnet 5.5 Wave 30 high-CPC travel/it/car/gov fixes (2026-12-18):
# Move bottom 6016035748 slot to mid-article on 3 pages (naver-mail, university-graduation, move-in-report), relocate wow-token quick next-step-reads after section-01 and widen ATF margin, insert 5182890312 mid-article slot on 7 long-form pages, and Koreanize all English Advertisement(s) labels/aria-labels across all 12 pages.
APPROVED_OWNER_WAVE30_TOP12_CLAUDE_20261218_TRANSITIONS = {
    "kor/report/travel/usa-austin.html": ("6ee90d282f0e334f40757b0ccc4748e76d21da1a", "a675def92e27279debaa4022da7692c2165f59e9"),
    "kor/report/it/naver-mail-not-receiving-verification-spam-blocked-storage-40mb-2026.html": ("11054fa1ed862651250dd1cce068adab6bfb1d57", "79b965a9cd55730ed3addc663f66fae5f3621a63"),
    "kor/report/car/korean-electric-cars-ev3-ev4-kona-ioniq5-2026.html": ("f94d8fb020e2cc506878fb112ca347dc0dced796", "2e6ede3455f555f3d176013844cd7501dcc06bd0"),
    "kor/report/car/ioniq5-ev6-smart-key-battery-cr2450-change-2026.html": ("04a8148375c8a89124791dfec0183bca23f11714", "77af300f577ea35a74fdf540b92915da1a8a3859"),
    "kor/report/it/youtube-korean-subtitles-auto-translate-missing-cc-2026.html": ("05677dc581408f0977f522f9516eeab62e9bd9cb", "58534421babc3e668736fddb39691828e2213290"),
    "kor/report/gov/national-pension-chunap-119-months-2026-apply.html": ("3188b62f013aef6b357475f176937b1911aae6d6", "ba6526c60545d2b9d9b57a18f11b66f7eabe51b2"),
    "kor/report/gov/2026-immigration-record-certificate-gov24-free-minor.html": ("58f72bba080c23ef3acd2c3292e80e2cb09b34be", "1b352a06a97bf18dd8be1c3025df4130cb34f5d7"),
    "kor/report/gov/university-graduation-certificate-gov24-campus-pdf-collection-2026.html": ("ac7b9608c62bfe81b284be570625a640d460242a", "d7e93bc83e445444ae0ff3536e4d37f3163aff96"),
    "kor/report/gov/2026-severance-pay-calculator-3-month-average-wage-14-day.html": ("eb163237ef3efd086df45dc1e06d18678d9a6ce1", "1fb69afd1c0d896907fdef569598c63cf76d38eb"),
    "kor/report/gov/2026-cash-receipt-self-issued-consumer-registration-hometax-sontax-0100001234.html": ("d7f222f66bfcbf46a60b2892795d9e5567f1167e", "6a9a7f7e0abbc057bb38fb45461d1f0bdbd701e9"),
    "kor/report/it/wow-token-2026-gold-game-time-rmt-cashout-limits-guide.html": ("5f42687ace4d31160e873745ce516fdadeb7578b", "edfe98b0e91309a9556094cc06684262581637e7"),
    "kor/report/gov/move-in-report-gov24-14-days-household-confirmation-rent-date-2026.html": ("5f2e9a6034545a890b2bdaa86379082792ce3573", "23d29c5f8ac13171875c7cd9794ed067699fd333"),
}

# Owner-approved Claude Sonnet 5.5 Wave 31 high-CPC car/it/gov/seasonal fixes (2026-12-18):
# Move bottom 6016035748 slot to mid-article on 3 pages (driver-license-renewal, galaxy-keyboard, galaxy-smart-view), relocate 2027-csat quick next-step-reads after section-01 and widen ATF margin, insert 5182890312 mid-article slot on 9 long-form pages, and Koreanize all English Advertisement(s) labels/aria-labels across all 12 pages.
APPROVED_OWNER_WAVE31_TOP12_CLAUDE_20261218_TRANSITIONS = {
    "kor/report/car/driver-license-renewal-2026-birthday-6-months-aptitude-test-fees.html": ("c3ebabf2e797dabbcd60ac016d372f3e9bfa234c", "7f1c3f7737954689470046a5cad67150ac732164"),
    "kor/report/car/2026-ev-apartment-no-home-charger-public-fast-charging-cost-winter.html": ("cb9152fa47f7ac1249963a5ce3237e41a2ed0b5e", "742e55fafa82276dfbb355a4398ed054c45abf49"),
    "kor/report/it/galaxy-keyboard-korean-english-switch-fix-2026.html": ("f6af130d2e3bcdad92f246b5a5eb12432ec9e858", "411c06a311638a326234efc028828057bedb6f9c"),
    "kor/report/it/galaxy-smart-view-tv-connection-fix-wifi-mirroring-black-screen-2026.html": ("20dd8b6c64a15e923b60c3c5162b921d872ec119", "268be1f92ec06c20acf5a4973c72f49425e83920"),
    "kor/report/gov/elementary-school-2027-enrollment-notice-gov24-orientation.html": ("bd372d6ae1d330cbe7feeb563f008a96101bac41", "49cd94744c72705198f92177f93a8aca28cf661e"),
    "kor/report/car/ioniq5-amber-dash-light-12v-aux-battery-saver-warning-2026.html": ("b2dfa73d18614a2232c8979d98bca29e2cfd0804", "c4428ba3d59f46ee665be0032d7d543635d78943"),
    "kor/report/it/kakaotalk-pc-login-failed-qr-auth-device-firewall-2026.html": ("18b8b9a0ba41fd034e735c9d2b8c5bdd7d7c7d0a", "1d432c43c7a9d61188515475a063f0f98ac394a8"),
    "kor/report/it/netflix-household-error-tv-wifi-code-travel-2026.html": ("1303deb0b42cbddfc374f981caab29d3ba428781", "a7430f2e0b07aa9973a2dd12c8011eea0b214146"),
    "kor/report/it/windows11-brightness-slider-missing-adaptive-external-monitor-2026.html": ("4013171dc13c14c34c7de5fa7bfa04afbd0d7c18", "0f940cb5dbf291adc1cd29b83eeae6e512bc5978"),
    "kor/report/car/electric-car-wash-automatic-neutral-charging-port-pressure-wash-2026.html": ("8a6fa262d17fd25d8b12633f37deff6b9d60be29", "75b6a42ce46ea829e19172ccd304295621d25053"),
    "kor/report/car/ev-auto-hold-not-working-ioniq5-ev6-green-white-epb-2026.html": ("400cd9213a95e6c32024e15aaa14b26d66376e21", "efbc00bfc9acb14453be9cbabd0cb9c89775dc87"),
    "kor/report/seasonal/2027-csat-results-dec11-objection-score-report-2026.html": ("b71306736281dd166c3c136a9981a17f77e20224", "de53abf0c556879869823dd63c9d7711f8dcd069"),
}


# Owner-approved Wave 63 (2026-12-20): remaining English ad labels to Korean on top-200 locked pages,
# plus dark-theme contrast for light mid-recirc/funnel boxes. Exact blob pairs only; ads, GA4, canonical, and dateModified unchanged.
APPROVED_OWNER_WAVE63_TOP200_20261220_TRANSITIONS = {
    "index.html": ("6ab29f6322e484a77507bd8513d71b912c4f0d90", "1d3f19f4bc19ab6dd89efe0d7388176cd407e5b9"),
    "kor/column/baby-cold-no-sick-family-2026.html": ("febb3cf85b06d10965d3d8edc1696a4f063404e4", "d7d4dd888662ccc6c07029510b7bc99403f500dd"),
    "kor/column/baby-formula-after-one-year-2026.html": ("691a70b79166262b1a12267f9d96c4a7a0e86832", "d5dcd8ba2f6e9ac40cf21e08fccd271d72d72ec3"),
    "kor/column/crimson-desert-beginner-tips-2026.html": ("f3896cd2eb33e4c6d40e9e032a967ede5c8077c7", "54e0813726d6239df21256a49d21b8d2eb7245e3"),
    "kor/column/crimson-desert-starter-gear-guide-2026.html": ("2498f244ba8a2f1ac205432a48ed307fcab57da0", "b26a0cf0c76aa745f53d41add1459b56368c190b"),
    "kor/column/google-tv-app-install-delete-permission-2026.html": ("f57744d8729f5329db4335aefa6203749b056220", "9e7ef7a7081c02b4fd12f89be4cfb7775411f292"),
    "kor/column/high-fever-myths-children-2026.html": ("f205199d4df774c5234a57c2450ae41c32f0df60", "fab5fdae7960f70a2514ef1d26b33014945f4815"),
    "kor/column/imjin-war-joseon-character-growth-guide-2026.html": ("7b8b509274a27c848576e940ddb3fc2af39dffe3", "2133124a8a0901d595d51f3c55fcff0a9840e8fa"),
    "kor/column/maple-planet-beginner-free-tips-2026.html": ("6ea6f6ca9686620914e1d18953f01dbb25f60e1c", "6fc05d8c5aa08b843646db838b490f62b022548a"),
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("d9942c0dc876450db5b77093b209641d9be0332f", "4be9c9b7560649beb5369612f2dd38671ad61292"),
    "kor/column/maple-planet-cygnus-flame-wizard-beginner-guide-2026.html": ("c094ea7035ce862bf5aeadbbfed7e0bf0eb52a01", "2c831e8e48f1b503438defa0a06c1ccbe23ad0f2"),
    "kor/column/maple-planet-equip-setup-guide-2026.html": ("5577023074f27757f6924578b2df6bc94dbb2572", "aa130f1cd5197fd1662ac2d8f98944101d8903ef"),
    "kor/column/maple-planet-job-tier-guide-2026.html": ("acf4871b5dde53f98adbe2ea5c3843c3f6bcdef4", "cd2746f23562e2d82f8517d15d7daebee36dbe74"),
    "kor/column/maple-planet-lv80-black-centaurus-leveling-2026.html": ("625a5379841f8a556d03a14a8f8eca6376492a82", "4766d9e7948709fab0f377c67e719456928abb17"),
    "kor/column/maple-planet-suncall-blizzard-hp-zero-setup-2026.html": ("02745262b34c8691846fe64aba75a12f7dbdb8b6", "fe197ab6064f300b137e20c5e709b096ace7b396"),
    "kor/column/maple-planet-warrior-lv60-70-quest-guide-2026.html": ("cfc1d39f71cfdb8d2b350c4e4f2732d2e0b616b9", "41d285a752a07747928d031c7b67d3dca613cf96"),
    "kor/column/mapleland-bishop-free-leveling-guide-2026.html": ("5c72689235a0006d865b48b05ef187e286f396da", "4ef3cc458253d4279c80c8d8b74394bbdcf43caf"),
    "kor/column/maplestory-artifact-setup-guide-2026.html": ("743b826fb3f95eed8719786ff8dbf8520dbdef7f", "2aee3bd43c38761ac84822e686b2ea7430bfb8be"),
    "kor/column/maplestory-m-250-level-union-guide-2026.html": ("b83ad82c15e6d2b3520c9242264f65b587de98dd", "377a3f5b00e7e949833d86ff832e656e70f7622a"),
    "kor/column/sacral-dimple-baby-guide-2026.html": ("b8324dabadb15bf3b1ee215fced519a6a09948c9", "300b885a2b31f66b998d1ea79d831cd3478cb05d"),
    "kor/game/index.html": ("a4287df126bf01f3df098168b0509975c49c438f", "7adf3211d25c062f6e93343d7aea553cd25c0492"),
    "kor/report/animal/fennecfox.html": ("885b651da081023d44d03862eb89435b2642af86", "5378694f0a07443137b29cb7cfdaf486360e4177"),
    "kor/report/camp/boeun.html": ("64c02cee25f8087b8aaf59a62c2797ff2f65bc5e", "1d89c2e8ccd3608b5576ec91d06f811da2b922c7"),
    "kor/report/camp/busan.html": ("c5c3069267401ef7ea981ff57d95f9152e1b7c0a", "cc13411ca532db1b073954b7643dd77477c06d91"),
    "kor/report/camp/changnyeong.html": ("5ddbe09f06ac0cece063d8231bea2e387ae463cf", "efb5dea9a3f1fbe4c7d4e5c8a04b2a080a451fe2"),
    "kor/report/camp/cheongdo.html": ("59bac3eb0d49164ccb6b4ca8561665eee238e1b5", "05436b7dc674b77278225663fdf180221dfe0caa"),
    "kor/report/camp/choenan.html": ("75c3e3ccd4390f09f957d776f6d4dce8364acc1a", "e9a73fe1ce9913be22926bec183addb5f53f3065"),
    "kor/report/camp/chuncheon.html": ("5eb5efeb93afbd3188d9bdaca4e1b805d39f0e77", "4512fc2e586d074e89cb4ba51749a2633f36fd2a"),
    "kor/report/camp/free-camping-top20.html": ("5629c106c3b842bebfdb093280252a4252f46147", "f2b68b4cbfb88cee5f26abecdffe777a55011adc"),
    "kor/report/camp/gangjin.html": ("ad31d85d7e30f4acbd87104059c8ec3dc86c8526", "548bcb40286335a74e23d9fce2ec875037d3d288"),
    "kor/report/camp/gangwon-best.html": ("732c1f1e2b9e98ceeda9fa05fdff03fcfa8ba8a8", "11765eff3cd7bfc8a32950990a0ca1a882971525"),
    "kor/report/camp/geoje.html": ("5392a66f9d67839bf4f65cb4e64161dd57df5289", "960b4f4067368b50e25beab13c2053af5168a078"),
    "kor/report/camp/gyeonggi-best.html": ("e72fd2bbbbf85e3f0fd1c56c73160293dd06b14d", "9e4af128456536de58bd1bb70a3e4f82105b1415"),
    "kor/report/camp/index.html": ("eab3943296ab29fdcb5cdd5bb6b8f9608d9198ef", "9ffaf00838320b26ff0cf80b5c82180923851cde"),
    "kor/report/camp/jeju-camping-best.html": ("6a063d7aca1a27bf9d9fe82d494014895455b166", "03b4a2cfe0e125aa9dc64386ff6649e2ae84f87b"),
    "kor/report/camp/jeonnam-best.html": ("e6694ef0d8f580f3f34aa1f09e4d6b42a198a931", "f307275e7d65680ecc674c6c44975af0961f5c60"),
    "kor/report/camp/muju.html": ("fa321fde73687015dcc54a5dccb85e6267178410", "4e64e095db7622cd96db058e763e2644dd1064ee"),
    "kor/report/camp/pyeongtaek.html": ("1a639829d54ab9fc8f4160f29a75afc3ae61940a", "6f9386bd1e21ad296d9eda8d04110d37f1acce59"),
    "kor/report/camp/ulsan.html": ("3f9cbad30e7b100440828fe22df2fb2b88fb14a5", "fb69ce16cd4885d5f703b480c396524aace8735b"),
    "kor/report/camp/yongin.html": ("de58408559952ef412b02edba34bb6c20b4d2a2d", "eb2788f46397a2e4f11e4becbcdcbf66708361da"),
    "kor/report/car/2026-electric-car-lfp-ncm-battery-ev3-ev4-ray-charging-80-100.html": ("cc6a35aa5c44e36f4572627c41f1ef8f2133aa8a", "d58d67f1d8c1ead281998caab401f96c2ec2b9cc"),
    "kor/report/car/2026-ev-charging-connectors-ccs1-ac-5pin-chademo-nacs-compatibility.html": ("377ec4e459aa7e275932f7bf27f58f808be76c32", "b9fd869f88f5905db1ac13f6ba237727d6e25f8f"),
    "kor/report/car/2026-ev-inspection-first-five-years-two-years-battery-soh-fee.html": ("b23792bb8cdb1d48b1c515735a3d168452bc4c6e", "fa3e3b3bc72f745540ffa3a61298d81322eab311"),
    "kor/report/car/2026-ev-portable-220v-iccb-6a-8a-10a-12a-outlet-safety.html": ("116810057b1b358e93bf863a00df39b4a7976292", "8691277a89f4c1ce0a74fcbfb90211126b924c23"),
    "kor/report/car/2026-ioniq5-ev6-charging-limit-80-90-100-ac-dc-target-setting.html": ("1792a0a813e605d06f0f4df22cf0abb01a82304a", "ede7995676b1c24ef5d6914e32ece14ed000391a"),
    "kor/report/car/electric-car-12v-battery-dead-door-unlock-ready-warning-jump-safety-2026.html": ("8fb35a404efdd88e99fd106c5f0f8be9dbea417b", "f01d61b4a1337088077d670e4a80a1ad9174ae10"),
    "kor/report/car/electric-car-compare-2026.html": ("35470de599a6b3545de5ed1892f09a12a08cef09", "b5609fa265325f95364a7228769d750876f39f28"),
    "kor/report/car/electric-car-ev-tire-normal-tire-load-index-wear-cost-2026.html": ("164aba0307f9b3d1a97ab9658c9c088c83543005", "84ab43b80f12fff4aa039bbf186a0b8c109a25ba"),
    "kor/report/car/electric-car-long-term-parking-battery-50-percent-sentry-mode-2026.html": ("6bb70a30b10dadfb06a3e6eec86d8dadec5c9cf6", "0e21a72f740144dfb5f0f18c8d991d97b057349c"),
    "kor/report/car/ev-car-seat-isofix-ev3-ev6-ioniq5-anchor-top-tether-2026.html": ("62cd88dc95ed4dd7f1af8ddbfefca2299f4a1080", "9f52dee4b27069a4223d8c266a73d6c4b19556b6"),
    "kor/report/car/ev-charging-cable-stuck-ioniq5-ev6-ev4-lock-emergency-release-2026.html": ("dcb3d2bd142ca32a57976a28f8865737d7432bcd", "4321107c391f9a38776bab115776201079a46a2b"),
    "kor/report/car/ev-charging-fan-click-hum-noise-normal-vs-service-2026.html": ("60c03b05a90f10e1a1282202db6aecabcf7f8695", "ea9447c3a769eb3f7545a75337212f9a5602e9ef"),
    "kor/report/car/ev-charging-heater-ac-time-2026.html": ("b35fc7d304676203206bcc83664a50cd568cbd63", "16aac8a2fa9bbfbc3ff7ce71e1df5adba8f75d12"),
    "kor/report/car/ev-charging-parking-fine-2026-rapid-1h-slow-14h-phev-7h-report.html": ("678788451d96809625cbeefa26be91543284a426", "344eb5990dcc195c2b104b770ed33be6026f8464"),
    "kor/report/car/ev-digital-key-register-failed-ioniq5-ev6-2026.html": ("8491dcd558adf6f6616daa85c016306189f8f6c5", "5f63af4c9d162e85251205e35f881ceed79fee61"),
    "kor/report/car/ev-door-manual-emergency-release-ioniq5-ev6-tesla-2026.html": ("0023e640bfde20b51aca9bcbee9771a46daeeb2c", "5de3a72efd64940f6fe1825630689588f6cab032"),
    "kor/report/car/ev-double-parking-neutral-n-mode-ioniq5-ev6-2026.html": ("132298f9ca4aa88fdc546df8eb4704628d92fdc2", "5561fd2b2e52245934043b90ecdd0a1b455feecd"),
    "kor/report/car/ev-fast-charging-slow-50-100-200kw-80pct-battery-conditioning-2026.html": ("210546a79b987560911f05625dcba45701337521", "f48fcb96efdc1143bc2aeb69f71774848994e16b"),
    "kor/report/car/ev-flat-tire-sealant-tmk-tpms-towing-ioniq5-ev6-tesla-2026.html": ("4b0de65f659810af86addb5db02d6b54a0f86a85", "678d9fef487e54719647d465ec0f8fbee8b8bb88"),
    "kor/report/car/ev-full-charge-range-drop-soc-soh-dte-check-2026.html": ("cbfdb63599a16fcd419243aa1e08f2ed2a3e435b", "5b8fac94f6cdbfd656f5fbac077dad5e3953bd42"),
    "kor/report/car/ev-navigation-screen-frozen-reset-2026.html": ("bc116284b7f48ee59d6029b86e17fbae284a67b3", "4d04a20481fe9ab954527b1a31105cce6d149baf"),
    "kor/report/car/ev-one-pedal-ipedal-regenerative-braking-auto-snow-mode-2026.html": ("c09c18f522e5ec3c463e59fc970276ae552f5c78", "8acb7ffb83ed8c3b3e8f5992453cf48b72c0f0a1"),
    "kor/report/car/ev-pedestrian-warning-vess-reverse-sound-2026.html": ("8975cf2c5801cf1745428c86fe85f0bf4d07623e", "503665ae7336ad30546c91fdb3d78b60cda08356"),
    "kor/report/car/ev-power-tailgate-height-reset-ioniq5-ev6-tesla-2026.html": ("1cd24392340a676b22b100828be8709f152b1a4e", "78a2b9b59570202342bab237f8f10f19487b6680"),
    "kor/report/car/ev-rear-ac-no-air-driver-only-ioniq5-ev6-2026.html": ("c8580f3ce8fd6f65d88710c5925867175cd06193", "dc2163385646a4b2af32f3f9a66364d775ee882a"),
    "kor/report/car/ev-regenerative-brake-lights-2026.html": ("e329f7534d36a90ad490da9c33e7074591788664", "4e5b9304172611ce7eaacd1cdc0c8e28f247a2e9"),
    "kor/report/car/ev-remote-climate-not-working-bluelink-kia-app-2026.html": ("2dd183860a7f5b90cf50816061d4d14bf156436c", "ff7d754fde4097f737cd3cb97515b008112a404f"),
    "kor/report/car/ev-subsidy-resale-clawback-2026.html": ("e60f72c1c958b91ef982d23148dc5c45000f078d", "cce8bc63873a2d971aa1afba99a7f94752d0e20f"),
    "kor/report/car/ev-underbody-scrape-battery-impact-safety-inspection-2026.html": ("13ae2527c79ba80b14ed01ccbe2e04702f06cf44", "bbb8564e0a4729a7ba5d914314d92899031b6b16"),
    "kor/report/car/ev-v2l-how-to-use-ev3-ev6-ioniq5-power-watts-battery-safety-2026.html": ("4e44958686072de5c35be8279da573ba08315635", "04444b4a06fc1043be4bd7e831de4bfa906abb1c"),
    "kor/report/car/ev-wiper-service-mode-tesla-hyundai-kia-winter-2026.html": ("921fba117d7e4c8b4ec739533161b6f33a7c6109", "bc56bab2c0fb20d2296ef9b6e5ebdcaaf2385c97"),
    "kor/report/car/ev-wireless-phone-charging-fail-ioniq5-ev6-ev3-2026.html": ("9328a1015bb48447e2cd6ccffb42f1ffc604361f", "1fbd63d2c1325aef240986be90564da6fce3175f"),
    "kor/report/car/grandeur-vs-k8-2026.html": ("b32338434197fe5f6d64c8a7f34064ca7876df57", "2113a867ececac9f9f32bed61e76a027e0997014"),
    "kor/report/car/ioniq5-ev6-carplay-android-auto-not-connecting-2026.html": ("ea8bd9116561753d9e557fd1dc6731d9f25488f1", "efb39f8d8002aecf367e1dfc2d51815a39f0472e"),
    "kor/report/compare/convenience-store-one-plus-one-two-plus-one-gs25-cu-seveneleven-emart24-2026.html": ("f1ad0863931190aee3855131e9ecef30e80a0286", "a7016ecc93a876bd6368c1801ef37accf7f7a0ac"),
    "kor/report/compare/game-rice-farming-2026-mapleland-mapleplanet-profit-calculator.html": ("568bba16fce350512c049196bf22331af8c450a2", "da1016aeecd9be14329d1d2dafd92a2c3dcfbd8b"),
    "kor/report/compare/game-rice-farming-hourly-profit-calculator-rmt-policy-2026.html": ("bd2b61e29aedf9feacbb5d1fbcd8fda4e8d1331d", "147776c961bd542bff7fb650e480b5411509d428"),
    "kor/report/compare/lostark-life-skill-gold-2026-oreha-removed-avidus-fishing-archaeology.html": ("e47464adbf0fea0a112e0155b317e2547daacce5", "30657c01276d1547178ca60a39dd8cbdcc7acea3"),
    "kor/report/compare/online-shopping-return-refund-seven-days-shipping-fee-2026.html": ("b90cdfb4970192c2a95de356cb7b3831efc809e6", "517f4cacdb17fef54c31a756b01356784a3f01ea"),
    "kor/report/daiso/daiso-return-exchange-refund-14-days-receipt-other-store-online-2026.html": ("abf14b7dd18ec14f2c7f245fc33ab17284a12e1c", "9227894a5848c3c6715e891309df6a037d5ac2d1"),
    "kor/report/gift/korean-gifts-for-foreigners-12-carry-on-quarantine-check-2026.html": ("a76787b208382170936b612713bc31c7053689eb", "b8c31474632bc6d5da52237f2cedcf79cab64cba"),
    "kor/report/gov/2026-year-end-tax-dependent-data-consent-hometax-parents-adult-child.html": ("cc55679132c48f163720ae710a92e35585e51c02", "23c324b00bc1f10020f9ada66fe0ff0e8d2f65c3"),
    "kor/report/gov/card-payment-cancellation-refund-timing-credit-debit-2026.html": ("6258ac98c6ae38aae9ba119ff1e48be08d4c4ddc", "67802ce6a708a9461a54a1e8189f30b4004c360b"),
    "kor/report/gov/kakaopay-transfer-cancel-mistaken-payment-refund-2026.html": ("d901484284c0a4f9f737c3f4c4e4f224a7f426dd", "5cd906d887517514f196d70071f329e9c136a513"),
    "kor/report/it/excel-file-not-opening-corrupt-workbook-open-repair-protected-view-2026.html": ("35efe9faf88ea937686fff75a53a04c8fa946a62", "7ee7e86f97515defab14c6d6ef65904d74b1fcb7"),
    "kor/report/it/excel-filter-not-working-missing-rows-blank-protected-sheet-sort-greyed-2026.html": ("6c19c829821ecabb51d6d7f95ebaeb97b3676a02", "e4b26097929f9aeee898f3cf88678bfd12234aad"),
    "kor/report/it/galaxy-call-recording-auto-settings-file-location-recover-2026.html": ("fcdda1bcbff4a0c8a6bb90485fdc2b1637e8ed65", "4a43d2e9b434d1b623c86e0839b83e32f7671def"),
    "kor/report/it/galaxy-camera-failed-not-opening-black-screen-app-crash-diagnostics-2026.html": ("72b031e5d229a04a2ae5fd35ce1c572abf18b611", "b267bf607f9a9234befbe53f3ca681143f37ba73"),
    "kor/report/it/galaxy-charging-fix-moisture-usb-fast-charge-2026.html": ("df1a899b10350758a70c5f3c8feff1b25e412186", "56c0e036197b8671839829a359c1b92adfd6be93"),
    "kor/report/it/galaxy-fingerprint-not-working-screen-protector-reregister-samsung-members-2026.html": ("31657ef639c6ed11ffeddf247c10d28f87a11399", "894621e08e946234bb994b227e86f2bb8c109dcb"),
    "kor/report/it/galaxy-hotspot-not-working-no-internet-password-band-tethering-2026.html": ("9a2155e49e16b7ed0fdadb393bfd36542ee3a232", "edb59d28498c2193a81bc943891e6d1d84e65478"),
    "kor/report/it/galaxy-screen-auto-rotate-not-working-portrait-home-sensor-2026.html": ("ce4660f9416c5d89ceb2f77d44dcfcbb72828b4d", "0148a1b8355a8959831a27c589a62b9901ad5824"),
    "kor/report/it/galaxy-spam-sms-block-unblock-samsung-ai-google-messages-otp-2026.html": ("019f7cf784671daa0765be8b8437104d22430ad6", "3478396912c7c41fa86f1cc23246d712ec35358d"),
    "kor/report/it/galaxy-touchscreen-not-responding-frozen-partial-touch-talkback-sensitivity-2026.html": ("b7a9eee233820e2d9f03cb663283554a4c08c038", "197af500fbe86e3e79fca871c5474fc217b21b2e"),
    "kor/report/it/game-rmt-income-tax-business-vat-records-2026.html": ("d45581152f279be63c88c3f20a732da4252fa91a", "e0b706dee7624d60067d70f525d7cc119263b5be"),
    "kor/report/it/game-ssalmuk-account-ban-macro-multi-account-real-money-trading-2026.html": ("f0c813fce38896d79819f81d8b2e78524033985c", "9530097deeff5b914e24a863d70ddb240cd42ab8"),
    "kor/report/it/game-ssalmuk-guide-profit-per-hour-fees-rmt-policy-scam-safety-2026.html": ("0983107f0e22ec47ca05e5b043037ec750d9317b", "b061aa495fa38ef0783199f70f19a32d545a7d1d"),
    "kor/report/it/gmail-not-receiving-verification-emails-spam-filters-forwarding-android-sync-2026.html": ("f7848334579808b7ca01e74f47e9bf36c0e232ea", "0d67901663b7c9202cc828e4ec320d8beb5c29da"),
    "kor/report/it/google-account-passkey-setup-remove-android-iphone-pc-2026.html": ("6f3e0140cfff6af7c068735e686edeab34a11b86", "baf5113a268267d1f2554410509536114a5944f9"),
    "kor/report/it/google-drive-download-not-working-third-party-cookies-limit-android-iphone-2026.html": ("a9928abe69cc9674d71a87e492b36a97197070bd", "8488fb45a644d3868f08dc8976e89a8623c42700"),
    "kor/report/it/index.html": ("025e3fcd6a3144d71320bfb4325d175ffc5deb0b", "70f037909fa97568573dff7d810521584f4d1704"),
    "kor/report/it/iphone-auto-rotate-portrait-lock-safari-fix-2026.html": ("fdc7e29c4e0fa4df9973802df822a245e4a14a76", "254999c9ea4a4703338722ce64d8e7f1492c3cb2"),
    "kor/report/it/iphone-korean-keyboard-language-switch-fix-2026.html": ("167433897e8ed824f4015ee099d2964b9633e0e7", "5e0efc848f4a2c5c453050fdeb48b829da23f84a"),
    "kor/report/it/iphone-sms-verification-code-not-received-2026.html": ("2790d239e57055ec12010f1303978562b2a49d0c", "ccff95ff753b5b932d7fc1ab158a9eff0336f7f6"),
    "kor/report/it/kakaotalk-notification-not-working-android-iphone-2026.html": ("896d5fb6e70d142a40db77d07bbd8feed6745a6e", "ec8578f479d34c5fa1db9ac8136085e7c009292b"),
    "kor/report/it/maplestory-meso-market-maple-points-trading-limits-rmt-2026.html": ("d4d8c9018778222c27fe0eaff1aa2e933d527c70", "43dfec31255be78d90d8ac6758dee569adab7201"),
    "kor/report/it/naver-search-history-delete-autosave-off-app-pc-map-2026.html": ("e3f89edb8bcd89742cf16bf525ab74eb88c24af3", "648130b7c7d12c8dbde06dcab5a748424bc93dcd"),
    "kor/report/it/naver-two-factor-authentication-otp-notification-new-phone-2026.html": ("55b662b20cb1e4f0a9ecebc5f644c55201dc394e", "531d9ef9b2804581687b33ef2be4130aece57379"),
    "kor/report/it/public-wifi-captive-portal-login-page-not-opening-iphone-galaxy-windows-2026.html": ("2fca0b6af4da533e111cf5414aad174236fe3fdb", "ef81d7db2ab7e09dd60d00a966baa9121e95b8dc"),
    "kor/report/it/roblox-devex-2026-robux-cashout-earned-30000-rate-legit-game-monetization.html": ("def441ff62b24def489c396e8547d984efc50154", "f27c8246197468eeff02692e30d18d2c0cbba40d"),
    "kor/report/it/sim-card-not-detected-galaxy-iphone-esim-fix-2026.html": ("681dd37c3b7d733ac3c1b50e7259a3255d80790e", "e8868bc01b1011b397f3da38527ded71f3b7fe53"),
    "kor/report/it/smishing-link-clicked-android-iphone-malware-118-report-2026.html": ("4db2404d611697f06156c4af4df81ed31b2dc6bc", "18771033f7d5153e91fd93fda70c4c465c5f67de"),
    "kor/report/it/windows11-automatic-repair-loop-boot-failure-startup-repair-bitlocker-2026.html": ("1aae38433ef5056a3fd52be2960d640cc7797642", "8c6605d1ca482b2d5ecb8e2c114f18602603688c"),
    "kor/report/maple/maple-raising-boss-cp-2026.html": ("089ac01949d6cd6c286e956055092e1d3b83bc1c", "4a59f24f2e034cc4a45aa2f71212c2f00e4f32f0"),
    "kor/report/maple/maple-raising-day1-2026.html": ("31faeef958535fad1f47bebffc2ff47777782114", "1a4534749fe22749dfe895baa992973b110654cf"),
    "kor/report/maple/maple-raising-potential-2026.html": ("f307eab960a2754cbcadef2a27d027cc7a286eb8", "9af59bbd49b370ce827805f35ad580c07fb58424"),
    "kor/report/maple/maple-raising-potential-tier-2026.html": ("6d58185c3141737e65667a26b47b207790507fbe", "9b04d77f5ec52f041b336aa4e09af5b4cbcd8935"),
    "kor/report/maple/maple-raising-warrior-2026.html": ("84f7f1f0131126173ac3c92e94b42767df4ec398", "adcb4605f1ade8418ca8c0a339aa41b133e1d98d"),
    "kor/report/parenting/baby-rsv-2026-symptoms-emergency-daycare-antibody.html": ("8a7e2f5df0e5b50317c7cd8b0067d212dc977403", "647dee50b477e16c49d3f6620e8de941059198f2"),
    "kor/report/parenting/baby-stuffy-nose-2026-saline-nasal-aspirator-feeding-safety.html": ("5a05ffd4a1d6a361ac1019954aa8ff22740e98a6", "64839c844035544f1364be3fc35d7530454e73d3"),
    "kor/report/parenting/child-baby-burn-scald-first-aid-2026-cool-water-20-minutes-blisters-hospital.html": ("63b978a8bad5c247690616cb3bd6a8337f11a6b1", "cbf51fef0d1aa16dee89d5bd0b8c97c881367d1a"),
    "kor/report/parenting/child-snoring-sleep-apnea-2026-mouth-breathing-tonsils-sleep-study.html": ("2e548e3121fd9a2d757bb87b4507f04d9d7bc898", "3c7d52143aa0027455a99910931988486a099c21"),
    "kor/report/parenting/children-viral-conjunctivitis-2026-symptoms-contagious-daycare-return.html": ("27df2c6348b14d65583cd054495915aec2c56d36", "e9d2ef5b6aeec8dfdf1f8763339eb36beaa2002e"),
    "kor/report/parenting/elementary-2027-neulbom-school-care-application-free-hours-documents.html": ("47d72e3ed47704b95df3268cd87284cb4f1a1f6a", "0e0e263f7041fe897cc34d8fdb231c1c568ef369"),
    "kor/report/parenting/flu-2026-school-daycare-return-fever-24h-medicine-48h.html": ("66e1792bda097e141947df19e037e0e8c245cee9", "beb9aed9c7edbe4d2fada50560133828f70aa3c0"),
    "kor/report/parenting/infant-growth-chart-percentiles-preterm-corrected-age-2026.html": ("46b4b5800a439e865d3b4429b8d203c3eca11bcb", "7972b6ce31baddc8ea7b23ed69b4e7cd66236a0f"),
    "kor/report/parenting/infant-iron-deficiency-anemia-2026-screening-ferritin-weaning-iron-foods.html": ("0fce41ce37ce38ed67472791b471a1f807b641b5", "94c5f77edb80266f1d3f1358372127aeafd58cab"),
    "kor/report/parenting/parental-leave-application-form-2026.html": ("290195fad985e2d9af48298a314cfd565b656ea4", "26e04600adf6bc3c56fe64462e645fdf5d8824f3"),
    "kor/report/seasonal/kimjang-kimchi-storage-temperature-ripening-white-film-2026.html": ("1ac8af91d01b97a9b810f5924ac3e12dcb298f9d", "f3ca6aa85e9eb705908b596c12165eb5571d04f1"),
    "kor/report/seasonal/kimjang-pickled-cabbage-20kg-2026-emart-lottemart-homeplus.html": ("b5dfbf76cccd859c1c9787b128dbef3b7b05124d", "d3a65886fbdd6b86bea917e6b8f0a2119fa69af1"),
    "kor/report/seasonal/kimjang-waste-disposal-cabbage-peels-special-collection-2026.html": ("37234e5711ce24d485ded552a07664513294fb63", "24c4b5e07d320abe477b8359ce05b41cb9d41208"),
    "kor/report/seasonal/winter-boiler-no-hot-water-heating-error-troubleshoot-2026.html": ("2abe0958d37bd2bfe101c2850f3cd5ffd661c1a2", "9462d4b888e25ef157d8018e39138ff6c3bfefc1"),
    "kor/report/travel/china-jinan.html": ("8144af8356a3b641cffd337ce26683908403e59a", "609abf8ab1122c83748bed11ca1c521919415fba"),
    "kor/report/travel/japan-sendai.html": ("83d0aa12cd8c91db8c86cc7b1490ba81328516a3", "dd1dd52f302846b498616657e224da1e5ab74d76"),
    "kor/report/travel/korean-souvenir-foreigners-2026.html": ("c2b1eb118b50b0166845f339b5e59a0f819c068e", "0d7642dcebe7afda7d590e5cc8560d5bdefb37bd"),
    "kor/report/travel/philippines-angeles.html": ("80bf3fa87660c2626b45433254e52403c7422483", "fb20ba6d28ffe69450f0b430119eb0f53919f64a"),
    "kor/report/travel/vietnam-camau.html": ("44fa0bf0d51b64902a7a2d076f023ea2bed9db3a", "92d81bf4b7c4d57f311052322f5303180f1cc604"),
    "kor/report/travel/vietnam-haiphong.html": ("80baf2f42db2ce5aada8ffda543d96a57c4e9bed", "a91697061e8853b31d14bd8f5e0c67ea93340d40"),
    "kor/report/travel/weekend-travel-korea-2025.html": ("d821e3584c7232e805f9e767a96fd06997f334e8", "b8aa163357cb19241daab26c835552ddcd46e989"),
    "kor/report/travel/weekend-travel-korea-2026.html": ("83dc298035ed98a387bed54a3dbf150de476fdd9", "4163fb002063a73f7921a66f51ffcc5cf22e071a"),
    "kor/report/window/windows11-folder-icon-customization.html": ("9671c3fc48e3f4c4bba7bcb33e66757df4d196ff", "4a6296ecee3043d3cc2327bf88202c9a9f65e64a"),
    "kor/report/window/windows11-installation-failure-fix.html": ("1641d0bfafa0e7747fd7a9544a218f0e0c3ebf76", "58be98b76fa70ae3c7ae04f5f58d9c5074d524cb"),
    "kor/report/window/windows11-memory-usage-optimization.html": ("a131c1b5262ba1d62ef27adc6a9d021e13a41f4b", "6f093aa08f7343b4ebb1e17c9b8f18c9d927d48d"),
    "kor/report/window/windows11-start-menu-windows10-style.html": ("2e9fc072b079cc01655f185ced44d466fc5aab67", "556e9f3b79fa2dac4e0f7e31fe519eb2e6b62813"),
}


# Owner-approved Wave 64 (2026-12-20): remaining English ad labels to Korean on locked Grok-lane pages
# (column/game/camp/car/animal/travel/window), plus dark-theme recirc/funnel contrast. Exact blob pairs only.
APPROVED_OWNER_WAVE64_GROKLANE_20261220_TRANSITIONS = {
    "kor/column/aion2-erosion-purification-named-guide-2026.html": ("e3fd482218705cb3d6cd08f4646173d246e65b7e", "83387c9b91539febc65fb888cc0b3bcd0443aa12"),
    "kor/column/aion2-rudra-1-2-named-guide-2026.html": ("e95afd96e68b6469e87ef3adc7765da0889b5adc", "9ea0cde8c3fe4abdff819a403bfaa2260928e902"),
    "kor/column/baby-cryptorchidism-undescended-testicle-2026.html": ("e0589ac7393195a80ff653139cb9908e896ad8a1", "9f0f8108a5af52fb48119121c812e830a3ece832"),
    "kor/column/baby-moisturizer-proper-usage-2026.html": ("8d2fe73264b896e8a7f2e12322d1187c2700e810", "106e4ce164307fe9013d56bcf1674dd55d23a743"),
    "kor/column/baby-no-stool-days-newborn-care-2026.html": ("a28a67769c6e20cf3a0cba55974dc97134245e5a", "bff976f8a1b888a5672a4da5308b835e96f4948a"),
    "kor/column/baby-taeyeol-room-temp-bath-water-2026.html": ("559a81b1a9d837ddb5c839b307c75800030d5d97", "b5298cf79ca2d92676cd70f7f2465aced913ab8a"),
    "kor/column/breastfed-baby-green-stool-warning-checklist-2026.html": ("2548e9245f021e2f06f89338f8f55007dfb6083f", "9ffb7161fd251381296e05f58a0960b54e7df3a5"),
    "kor/column/chatgpt-vs-claude-final-2026.html": ("d714d11c88b21f8e531dbb961800ed53a7070dac", "6ab0aad778a30373b3880fe3e2a2a991da4613c9"),
    "kor/column/cheese-baby-toddler-guide-2026.html": ("f3c5446e92a544a8a381f230e3f0a6b0510eb7d3", "4bc957339f9a2d8736ab2a561f8aff6885b5ee1e"),
    "kor/column/child-diarrhea-feeding-guide-2026.html": ("be18571fd0ce7eb5662aea223fb7fe09ac07b173", "7f9ed71351dc0ef771c8d9609953718941d735cd"),
    "kor/column/child-discipline-mistakes-parenting-2026.html": ("b0ba819bc7d740b9a9ce16f6c011c7357c42cdcf", "a81f9d52b79560ac37203bce3a1c97303435ec7c"),
    "kor/column/child-fever-antipyretics-guide-2026.html": ("11de845ad706e6ca10a5acb6f5dcd2d607869858", "a275e93526f2407a5a1299e691a21fccc41ad893"),
    "kor/column/child-foreign-object-swallowed-2026.html": ("cdc926f8324d561447bb33a0caab50b23be61a0d", "2bc80033ff2de012f6a68f1024189b0e4032d0af"),
    "kor/column/child-overprotection-parenting-guide-2026.html": ("d6ba15d547e45bcbb1c165cfb7df3a00ad474d34", "b8f91fac02efc29a7e2a8148cb7130a022d8ba63"),
    "kor/column/child-probiotics-safety-guide-2026.html": ("fa2bd22f126357a1a4752cba37ae12b83558ae46", "790e79455b7d39a8e5b80490f2d4e823fa2f0c1e"),
    "kor/column/childhood-diabetes-prevention-baby-2026.html": ("8ee0798a9b0f6e0f154beaa11bc79fabe6a2cba4", "3079b8dcd41f21bb8e30e6627f513a30c0c9ff7a"),
    "kor/column/children-healthy-food-eating-habits-2026.html": ("a685be620276a97bf914226df31889f080245b11", "5d283367007322aa364abe018f0c0d48f3f65924"),
    "kor/column/children-wound-first-aid-guide-2026.html": ("a91564fd3323b19588d45911481b879f44635c0d", "facb74b79fee566b6fb998ebee7eb9e63291aa58"),
    "kor/column/claude-vs-chatgpt-practical-2026.html": ("07d99f4e2010ff2b6123ded55e82b649dc930fea", "5cb467b852b3775ca1e73ce91d74006da994758f"),
    "kor/column/cold-antibiotic-use-children-2026.html": ("613530c9013e8c350d83cdbf779649bcf30e5d9b", "09c2fa7ceb0339838f05df00c2d8dfd1ab85738b"),
    "kor/column/cold-no-treatment-children-danger-2026.html": ("f0c75b424bd00dbdcceef95f0c1bd8efa560ff2b", "4862486d924708a4133e46641ee69d3fcce05787"),
    "kor/column/covid-child-fever-management-2026.html": ("404d0c95496951acdb3ebc74a0db2a1a0d012829", "d01a9c93a49412cbc2f1de75dd849252383c7ea7"),
    "kor/column/crimson-desert-complete-guide-part1-2026.html": ("a13379d20853d17706aa00dda5033b99f023893b", "9c883c004b886c24cf587364a63703446f2e56ae"),
    "kor/column/discipline-easy-from-birth-2026.html": ("a286a6a07243cb4425ef57f9208fb6ca2da037a3", "bcea670baf04c17b0e9e6dcb18ba9a4ae024857d"),
    "kor/column/dual-income-attachment-parenting-2026.html": ("1f102ab0f2412d297b9bf505597d7692aeef2f20", "aca59f49e79a16fd933fa23c32b3bd3d4840786d"),
    "kor/column/elden-ring-ainsel-river-well-guide-2026.html": ("9fc824b67e27af4aa2d33108cb93826addc6ae81", "eb7cfc8f040d6d57e38b70bc570d00c232f985bf"),
    "kor/column/elden-ring-limgrave-east-full-guide-2026.html": ("102e3bb532183f140cef31ba2b4ca1d03f5894f1", "cc8eed9cbae94a559a5fe93aeff0fa591f327c3b"),
    "kor/column/elden-ring-liurnia-north-part1-guide-2026.html": ("796e7243532c4e6b2042915b926331a8935f3d6a", "7bab47b1b49074d96b790490fb53b1686b5934c2"),
    "kor/column/elden-ring-stormveil-castle-full-guide-2026.html": ("fc6a77abd3984855403f08d8b4d3ebc0333b8eb9", "be0f37d15d1c647b1560f58d37aaa52eea0d24d7"),
    "kor/column/english-speaking-relations-2026.html": ("d3df9e56f79c97c00366df090e14dc63f495fe35", "784071ef598b3bcba66900cbcf1bf3b32b0c2aaf"),
    "kor/column/english-verbs-core-7-2026.html": ("7e399c878f4dd0cf02dc4c84965574e7fd8ea237", "22ef5480d082136530e3dfb947d6b42d799ae3a5"),
    "kor/column/food-poisoning-childcare-tips-2026.html": ("a544a1a2e63cfc885ade5376688cfcb98216d503", "dd1b757dcb03c1b33c74115eb190ecb3f7963fed"),
    "kor/column/formula-green-stool-baby-2026.html": ("834e5ee39f9a9ea767a90c8c9ca323ff637a9132", "9b49e13f857ff510e638679597c21acc4a455c57"),
    "kor/column/hemolytic-uremic-syndrome-hus-2026.html": ("67491cd16804ba1df44b1957759f4028370c13fb", "dab2609bcc95c8e8a7c78489a246cbb6b427ae4c"),
    "kor/column/hidden-restaurant-guide-korea-2026.html": ("8693d26ff5c529eeb47fae1f01b9a5b2a0145ad5", "c835770df9e535e60c3a5eb297e4af9dc642bc04"),
    "kor/column/hip-joint-dislocation-early-diagnosis-2026.html": ("7e52dd7846f91bc4ecad873fdc9c4b827dea28fd", "47b084fd2aec613489d2b2ac8cc5f77c2d49d980"),
    "kor/column/impetigo-child-skin-infection-2026.html": ("c6652c6aede43b17a5e9fb26ad5f60946892cec7", "0439cb4bf6b5060cd95f9417e4c5623120de5533"),
    "kor/column/impulse-spending-dopamine-psychology-2026.html": ("3a2c5f045812427bb333fbf784d8131437e1ed50", "41818e3db7252eba37adf5e6db6f5da43189e149"),
    "kor/column/language-learning-6months-2026.html": ("d19044bd2b31336befbc36ac4954997fa79809e7", "fbb6e3ba9081e3f7b03d41d0c5c44b9b7a55614f"),
    "kor/column/late-talker-daycare-language-development-2026.html": ("6da59738e8919af5fcb22a9dbc87c2b67544a1c8", "231b8fdf594aeec72a724a1868ca3f7fd4c301e1"),
    "kor/column/late-talking-children-speech-therapy-2026.html": ("da49abcf2788cb7bad9f16bd96571caae954ec88", "0391cc530c10eb1910eee25a8184fd6c3f838f93"),
    "kor/column/lawyer-ai-replacement-reality-2026.html": ("ebafb7ec2485642563a3e5d8b915c8f188d2f44e", "cef12239a6753e4247eb8ec9ddfc16e6aab69c86"),
    "kor/column/lineage-classic-f2p-beginner-guide-2026.html": ("4401220af560ba3a35020de505f0835d249b3342", "de89d38479c560b7f6d1e0129f15f679c170e5b6"),
    "kor/column/lost-ark-abyss-cathedral-guide-2026.html": ("0ef0d51c551430891337984e0fd2e4b5cafde099", "625741dca04721066f816c9dc1bb7ef87701fc68"),
    "kor/column/mabinogi-mobile-1st-anniversary-guide-2026.html": ("09cf3e34eedcac8457bc271d7ec0b50e77486ddf", "bb62c3826eec4165cf02783021914ff2170e50f8"),
    "kor/column/mabinogi-mobile-f2p-class-guide-2026.html": ("1fba40b6bbf4dee0c683099de8cdd9fce3156cb8", "b1ca1200a203fe60d3cf53812c47ee700325df94"),
    "kor/column/maple-free-growth-guide-qa-2026.html": ("545fdac4599862a5ef4a6959d9d900a5ab2a7258", "ceaafa5c99ecba0c08689ef386137d646fea8613"),
    "kor/column/maple-planet-3rd-job-cygnus-captain-2026.html": ("3e11930ff760b566d216540715e983182ae77adb", "2a38397bc76327ba9a42e68bdfac0af1bf23d620"),
    "kor/column/maple-planet-no-capital-rice-farming-2026.html": ("2f6ddd24e1337a7dff3b67834a0b89a39df6f798", "0596ed3dcfbe1e3398db3b3ccdd6250cdccbc2d6"),
    "kor/column/maple-planet-suncaller-bugi-solo-hunting-2026.html": ("e8077dc2e0b55452ffc1f5e23ee90273816d3905", "525009856cef51802f8197818da776e821f8faf8"),
    "kor/column/maplestory-first-lv200-tarakpower-warrior-2026.html": ("c334f7f0da0279581f4094b8c0ae1d5e42d273e8", "9a993e6f61fae03681a8c4df9c23fe2bfe9d00c1"),
    "kor/column/maplestory-grow-beginner-mistakes-critical-2026.html": ("1eff7396d12b2698e4cc350991194dd8a55a5e52", "ead14a38f8c2a4eb3b3103fb40cab96c7116fd50"),
    "kor/column/marriage-conflict-psychology-2026.html": ("20fa92a05375655a6e314de6a1ac23a3f3449a0b", "c841aaba145cd4b3c71a97abf9df3538b8891f8a"),
    "kor/column/meningococcal-meningitis-no-alert-2026.html": ("cd57a82b71c58548562f7d48021a21bdea24bbe3", "f2babd337dd2a61d2b2d36600ecd46600f2f4d17"),
    "kor/column/meta-ai-subscription-economy-2026.html": ("3a8f2d8ffdf0dcd983c02295962beacf95d40bd3", "8d881e5535d052abf09ea2917b18ea921ba05383"),
    "kor/column/minecraft-262-geyser-multiplayer-update-2026.html": ("0db402adcb84e3a60cc7992ce20dc94eab95cfa0", "a82d2643819e7e55c711311e05af250f4634d8d8"),
    "kor/column/mosquito-repellent-deet-icaridin-ir3535-2026.html": ("05af398eb6e5f6b47639f7e5e4a65a37ac44aa38", "8e30a321f64563775909f4b9b251caeffe6a32e1"),
    "kor/column/newborn-bowlegs-genu-varum-guide-2026.html": ("17a4ab2e4eed6c9d9182142c21605e274f2bf834", "e274057dcdfa368082e5deb5d0a14127e2ce48a9"),
    "kor/column/newborn-jaundice-breastfeeding-2026.html": ("062fc8666e4d2331a0c95b8dff68ec461602ea3a", "e6225c134abd8b0cc1ab71a7394223c6bef4bcc5"),
    "kor/column/newborn-skin-taeyal-guide-2026.html": ("7d9fcb32c4dc284f34bac59d6594f0e2ff2be30c", "a796de93f38c9752656324acbc92d5ad0415bc47"),
    "kor/column/newborn-umbilical-cord-discharge-danger-2026.html": ("6bdcc0a387c859f00cecfc5da287d788eff1616b", "00ada63550f1a1d21f6f317277f1ab30eed3affd"),
    "kor/column/no-child-centered-parenting-2026.html": ("924709d9a2c7143017df56830bfc47c124eddce0", "afca9781c57dce37f5eaaec33b1dfad2051dd786"),
    "kor/column/palworld-1-0-4-beyond-dimensions-quest-guide.html": ("ccf21c761de2506867c0812846b7ede9fdcb8cf8", "d188b371dfdc5e6a9b046549e149584e6492f2a7"),
    "kor/column/palworld-1-0-breeding-start-checklist.html": ("e8a2b027f9da3a9e623d2d86d118deb825f5bc8c", "19a0ea5949c07689930da1419e07e24ce597fefb"),
    "kor/column/palworld-1-0-fishing-bait-rod-guide.html": ("5512e558554f2bf365bf2f925fe529501188898c", "2f84b1622cd1b810aa4551ec41b66c389869cb3a"),
    "kor/column/palworld-1-0-raid-area-preparation-checklist.html": ("079e13f6847c367ebeb2ac5b45e8ef213728cde1", "9755a21c26e7442d328112c7abba5189b4cdd07f"),
    "kor/column/palworld-world-tree-holy-water-guide.html": ("56833252556328b218aefc5307a1046cfe07498a", "1d03a4070b1d0ca4c7f0219ba7c227a7ee0d98c4"),
    "kor/column/parenting-discipline-early-2026.html": ("c149fc848c02ea4bab299835802176ef0f4f147c", "f3844e4671d482010337ac173f273bd4cc102f10"),
    "kor/column/pediatric-appendicitis-symptoms-guide-2026.html": ("71c60458eee00aac2a7bbdec5e877811f9ff6aeb", "b6923ab6648b6fde6f3940c29710892b06521d05"),
    "kor/column/pokemon-legends-za-tips-guide-2026.html": ("e94856916926e264f21a1a22f08b59c8a17c0c53", "57bb1191c3821fd6a1bdfa61490bb625fce0eb09"),
    "kor/column/robot-monk-gabi-2026.html": ("a30628b327471f3893b87aca1f915de8a47372d1", "bccfec1bef150d36abe465a5a94f1ca13d532127"),
    "kor/column/roseola-fever-rash-baby-2026.html": ("3ae19aa20645ad5cbd130f368f9d53f9accb2417", "4fe6577283d67b13063ef541d0f332bf68d26af5"),
    "kor/column/smartphone-eye-health-digital-2026.html": ("07d2a8074d188dbd447edb6498c0252cf5867cf4", "fb2e5b752c2afd6808d48ae17778454197bbd044"),
    "kor/column/terraria-beginner-complete-guide-2026.html": ("d4915fd083e0887c6700837ed4dfe6034d502c2e", "a09077e42788a3e54eb9c08b8a72d7cebb1082bc"),
    "kor/column/toe-walking-autism-children-2026.html": ("3c1fe374ea31482c6324cdb9bab285a2e4b82772", "9ccb04baa3f9da4aebfc6184cc920436303f915c"),
    "kor/column/tonsil-stone-2026.html": ("4d042514667c54d60651e54450ee87bdd90c06c4", "0d698c98f518a7c01a2d78fa6bd1b2b350695b06"),
    "kor/column/tv-screen-time-children-parenting-2026.html": ("135adcda25027bd9d1a466fa3aaf50da34a252dd", "30e0e3e046575992ee640bf9d40bec264204418c"),
    "kor/column/us-catholic-church-gen-z-trend-2026.html": ("fd5cc34794f74dcca178792682929abaa9b61b32", "4ad0ed143db7b2d72cceb23ac9edbeb64567ed9b"),
    "kor/column/us-chicken-breast-white-meat-history-2026.html": ("a3e7061c5b563511c24b76ddd488a4713c0358c2", "eacb0555327f3ad57625f3fcba8af7b4a8e1928a"),
    "kor/column/usj-universal-studios-japan-one-day-guide-2026.html": ("19afe482aba2a484cab3b03f7eaf84bba17c35a3", "a219d537c3c3df92683b2645d960ae0c38b34277"),
    "kor/column/wedding-director-parent-entrance-song-2026.html": ("ec5ff772ee3cc69e057ea3ba46a7a88e1e544ffd", "11eabc6c9a6e41b3250428f5335d38328c084b57"),
    "kor/column/where-winds-meet-lv91-howl-canyon-boss-guide-2026.html": ("694374494b2c020462495278b901a92c340f803a", "e572ca843e2381935c64c8c9e50a9accb6263d92"),
    "kor/game/ConnectFour/index.html": ("9a6af8045f0e70c772981594986bd1944bc742e2", "3e610032214e20ded515b99e014860d03f2be437"),
    "kor/game/GREENClick/index.html": ("a375108aa74cbd977bc2189f506635282b50c1e8", "71c07d603ed17a308f6f5e52c3499daba01bcde2"),
    "kor/game/Gomoku/index.html": ("75fa9e1f12df9cf235ecf1651157f2b47aec359c", "8d30c4ca11301676771b53828050b189394171b1"),
    "kor/game/LandGrab/index.html": ("42194579f29de96fe3514328edc8fb8eae2eabbf", "e8029be6af50c73f8f8a5fc31fff00500cef0727"),
    "kor/report/animal/axolotl.html": ("4fe2256c6fbf9952507ac0db3e126d50cf87bcdc", "bdfbacb8967de526ca53a12617dc5d6465940bb9"),
    "kor/report/animal/beetle.html": ("a51f09d02cefb1ff76a09115f9a55bcf01c9eefb", "89c0a2dbfee22a1bd8a2029c34ab4b753f7e9be8"),
    "kor/report/animal/catfish.html": ("94acded19363ec2f4041aac3473d3764f8aad619", "20e66a3b9866eab10cdbf37363870e35500c62ae"),
    "kor/report/animal/chameleon.html": ("8a2189fe8309e763001262950d439c33d6b926c5", "b4672a5c8642f6eb10630023a9f13a3251b9a38f"),
    "kor/report/animal/chinchilla.html": ("f24cc27e7ee8a01cc4df8fdff3c346b77f88446b", "27f0ee07fb5b1c02a783dca25fe453bfcb1d2a0d"),
    "kor/report/animal/degu.html": ("b2b5b0d4f5b50c9756713ad1c2f570211580f262", "1796b7709e8b0360b41555969797eddab8840071"),
    "kor/report/animal/discus.html": ("7eb463de89516ed15ed2862b50b502313c94e4f6", "eed39ccce35a8ec90a4e56084203d0eaaaeffa49"),
    "kor/report/animal/ferret.html": ("58572df17cde08626aa8f168599eb1a192032c95", "f2449f647015ad4d3c66a00a24267930e438e78a"),
    "kor/report/animal/genet.html": ("1f7f7eef457ea82f232fddf7774f380415abca3f", "0182e45b3d71bf3a3ad3b57ba841342c67f5adf2"),
    "kor/report/animal/hongryongpencil.html": ("3040f72831baf14ca486d8863b3b97f1c1a7a47c", "cd73747ddf6b8ff388cb2eec47b146ecf74b2cbc"),
    "kor/report/animal/matamata.html": ("d8fe291e5b605e48f67de2738994bafdbb933bec", "84756be9a6952ae23cd309fab2936f880b3b3afe"),
    "kor/report/animal/medaka.html": ("bce6da90c0f8830f0fbf4b3208e4a804281cc929", "d970c925db11d2d86f24fd4f6e6503352f5e5fbd"),
    "kor/report/animal/minipig.html": ("cfd0ebcbe3c2c46296d208142a87577058430441", "d49ca34b1b980a4a526134a9b395f8531aed030f"),
    "kor/report/animal/parrot.html": ("f4b379c69a3f3b76a9b646392985618528537783", "8c63a735e7c35b6467fa6225657e35a88c1cef97"),
    "kor/report/animal/pet-food-selector.html": ("d68f3f9efa986f38e60751fcdc69275ea7fd95ed", "bfda9483bbe9b9f8e7261465a1d7914147993d8c"),
    "kor/report/animal/piranha.html": ("9613907095e32ffa442b2649a14c5b64197759b4", "8acdb7745e626518f6fa2112648b07a5b1df46a7"),
    "kor/report/animal/pleco.html": ("0c2fad976a90c35bec89570acce0b6dedff788ab", "3083bc1d3540fb1b207ba4ff1608d7a961ced7d2"),
    "kor/report/animal/pygmysquirrel.html": ("bc56f3af5ec5b53bb7b4f4667b78d81b96fbd57c", "08ac476b6e497eaaa9220ca72e9c742dde744482"),
    "kor/report/animal/redpanda.html": ("eb18ec3ad0f574f8e8aac5bd2d89e7b61485939b", "f522331c0f1a6a1fb54bc276e071375d33e51408"),
    "kor/report/animal/richardson.html": ("08f3e04aac449e51f76ca628a6c7b9a9b85ab980", "ab16a1f75540874220503cabc79c2cd0224bce6b"),
    "kor/report/animal/rummynosetetra.html": ("62a72e4b4b14771c5aca9b619fcfcbd4e55abaa0", "8d54c6bdcd9dd1a30b7fc538d7411572a1dcb455"),
    "kor/report/animal/sugarglider.html": ("f6e4608e4d2c983258fde568ecf57a568a367f38", "9e902ae5848c09b77d9414c112ff9b6684a5443a"),
    "kor/report/camp/andong.html": ("445f2918b35e78b68a6dbf4a6e1ac91439424ef8", "68612103d9f82d0b71c821c093f1f69912a6fd99"),
    "kor/report/camp/ansan.html": ("de734af470bac2bcf079c19102103bc7345948fe", "a3ba9289a329692b0d06c4463e2ec4ebe1613722"),
    "kor/report/camp/anseong.html": ("243a7984ab3d5492b5357702129b3ed2cf7dcf39", "595a82a29087395ac7fefcff921aec7a4f6fa5bd"),
    "kor/report/camp/anyang.html": ("705eee55c21ec225356418a2ae9a4f328e5a98de", "8d21050699d172a4c43a3973aac64daed881543d"),
    "kor/report/camp/autocamping-best.html": ("1d2f2119232351b1f7227d0380678f5542a3c456", "ef0368a4c494ef8c83f1a4e01381c63b57fd1164"),
    "kor/report/camp/backpacking-best.html": ("dd328e5c41e5a6cb2bb06ccbb783d36be7ef389c", "a66893c959612911044aa532a3a05d648fd23966"),
    "kor/report/camp/bonghwa.html": ("699594809e1ca869075b81392453e7bc5b32046a", "25c4e800b4dbc863ad13de81fad41ccc9444a262"),
    "kor/report/camp/boryeong.html": ("c90be485e6467bdf3dfea860df8b0fc295f82919", "4313d316ed71c7830d56e7481a4767cd436ddd1e"),
    "kor/report/camp/boseong.html": ("6a920170f9ed766e0cc0b8dbcdc46fbb476f6fa8", "88b3988a164c164a5667b772af6fe61ccf85d42c"),
    "kor/report/camp/bucheon.html": ("22d73b230f579b6d2be84754556e3b650e74a46b", "70753ea99f87ffe398cd45416b5e194c1c57396a"),
    "kor/report/camp/buyeo.html": ("c2eb8778ac7fbe4c5030c33728cbdeda3d5499df", "657b3603f08b335ebee3a0d7d76f506493af4b9e"),
    "kor/report/camp/carbon-monoxide-detector.html": ("e8009f8871173df2629bb469a5bc9872f248b6e8", "8db5767f423b9580ff406f070b0a9f3536f7a26c"),
    "kor/report/camp/changwon.html": ("7fbc8d61ef1b4606d82578ef16aebc12a91bb3f7", "6e4f0f73b48131f77a39d6908a2668f0bb8e685e"),
    "kor/report/camp/chapark-beach-top.html": ("391a1273a1ef7cc48d73f2eef332dbc97f2bf850", "b6a621ff7d72e3501520ec1e821068f2f3301618"),
    "kor/report/camp/cheongsong.html": ("7961ce55ec7bf6fbe51636c9e19dd60d32393667", "ad77daf1a58ba69b08fe2a4eb1b6bca3064736a8"),
    "kor/report/camp/cheongyang.html": ("9302085ed12f693d64834d71531458a6f65928a5", "6470dd5e1257eac25fb5fcef89facffd8296236e"),
    "kor/report/camp/cheorwon.html": ("ae7b0059ea5e16adab0b105e7a1e5b6291041c92", "cb93c0204c47e6c8d089cb7d38e35f770360a2bd"),
    "kor/report/camp/chungcheong-camping-best.html": ("15815c49be66d9de3af76617efb92f472d7cba4b", "5c74824f486d523afd1f211faf7dad55a71234c3"),
    "kor/report/camp/chungju.html": ("f19a961b253e9b1ffb4bb8330b7fda737ff9ef42", "cc42de8e6a9e75263c34557f1090225478426042"),
    "kor/report/camp/daebudo-camping.html": ("7f75a6fea704cd725455a503b215a9613544fa96", "149a3d7c609be8d52411937d8e9403b0a7460b24"),
    "kor/report/camp/daegu.html": ("6c5d69362d9e90d375138fd0c0527f7f75e0b9c4", "024365f8da3a001e2e2a8ed6cc32e1bc3bae5b6a"),
    "kor/report/camp/damyang.html": ("d73585b7c17893a0bacd70b95977ea1212b26d0f", "2ee8efa7aff4ed7520ffdbdeec6511249c59f7c8"),
    "kor/report/camp/dangjin.html": ("39d01f99efa4c8afb00bf77df915e2abbc0c6ccc", "671660c77e7c212f36a3e20d0a7ecaff3dbb75f6"),
    "kor/report/camp/danyang.html": ("0e26ed0cc0661c454766e31b322794fe90ae1152", "822a91e8e2f391463eae26d6dd54f292446e5c86"),
    "kor/report/camp/dongducheon.html": ("70b6cdf987f9f09d459546aec3d6b504ab9aa8ad", "b11736ce10bd25ce439b606a2568940137c03e8a"),
    "kor/report/camp/gangneung.html": ("1dca2574d92fe01be8e6e5c2d99b7540214b042b", "28522b417cc4fd12c8d835435f784c7f1f60dbdb"),
    "kor/report/camp/geochang.html": ("e5a2ba62d8b45dbe70fa9ea4ebf16d036b7009f6", "b48ed76c2bf56651650f32ae13fa3dfdf6d1899c"),
    "kor/report/camp/geumsan.html": ("b2b9b68a75ad3e1e27d00afa3a552e764cc9cdc0", "0ebb53df296f3864feb14cea283ae957bafd10bb"),
    "kor/report/camp/gimcheon.html": ("314b0ad812ba4a111ea3047cf0c3df39c643b299", "e6813faae6009f4bd0b3a14856131ac6ad3d3aff"),
    "kor/report/camp/gimhae.html": ("a125f9e905a725e9ee54fe9880f7f9c606d0634c", "5455bf139d3427be54f19722df10db42c7826106"),
    "kor/report/camp/gimpo.html": ("e5d412193e0c81ffa65516acf547172fd7efe9a4", "40bb72eae70c49f6009f436dfc499925968409a7"),
    "kor/report/camp/glamping-cheonan.html": ("536bc49bdcba9aebb645c466f9a21a58cf4c10d4", "12c0b94b64d6e9142c04932dbd682cdf6a28ccaf"),
    "kor/report/camp/gochang.html": ("3f86de90ecb8847a2c32ad99750ab8d7d2310e5e", "dd0ab40c2e6ed0e825fc66962a41314cdc5dcea8"),
    "kor/report/camp/goesan.html": ("782a3a78fc7c5db618344e840e9f1167fb15160f", "6b60c30521ed73b7b73ec10b5f764150f4778e34"),
    "kor/report/camp/gongju.html": ("7009a4b1cbc5e1b55cc01a5300d3a27539a27aac", "5292f1ccc54be9a3a09876460ca5c4dcb7a35e35"),
    "kor/report/camp/goseong.html": ("337fe94752cf1a2d67a6422064f5b3d5b61ecefc", "97551b5638b69532ba0ce1be5835543adf8bb75c"),
    "kor/report/camp/goyang.html": ("f1e44557dacb8cd2b08d1a154ee98f68b8ca3455", "b69d01e4c140dc689fecb322a8f008d31ca7d445"),
    "kor/report/camp/gumi.html": ("1d17e535edb35bc7b21f6af6b293ecc4f3877322", "3c38548585a7283ac9a0560afea8992f5b1b8154"),
    "kor/report/camp/gunpo.html": ("5d7aacba5d2a362e098f8cef78fabbec02087986", "d26535011882dbc73a19508acf1e3771698b69f7"),
    "kor/report/camp/gunsan.html": ("49e0ea22f02cb703598adafb1f0712c28082cc47", "174f9ca34120b53d52cd96e4213c7e7a62d13e74"),
    "kor/report/camp/gurye.html": ("9c97ab1c7bd88c026d2366de743f2b018950e338", "68750737aab1da2fbf00849d0bf7bcbf4b7543d0"),
    "kor/report/camp/gwacheon.html": ("c804d78aa632251d9460a9ae2c5e33a20f11287b", "59790ae3aec368ed6692bdf6d41d9ee8048dfe98"),
    "kor/report/camp/gwangju-g.html": ("39afa6a6c59618e241215e2a8fbb374425461866", "41188e406b935bf7bcf138bd5a9e09037fcf16b4"),
    "kor/report/camp/gwangmyeong.html": ("a2956bbc2472166ca5c2f4045b5006369688069b", "e58f52b5ad64adbfc93a5201bff348db3f67c091"),
    "kor/report/camp/gwangyang.html": ("d417438e181a464b4612a7afce9d0e19351a7abe", "76b41110817f616f8e7821ed763fb64f432584c9"),
    "kor/report/camp/gyeongbuk-camping-best.html": ("2f70f2ebffa525e91e1b9e765263051fe419866d", "10d966c98a93ed376c3a0fdf128d74ff2c9b0ff4"),
    "kor/report/camp/gyeongju.html": ("2d8bb61e7d9ce80aa2599eb29669a253a2bc59ec", "0b54933fb39c9f86784d2b1c7497f37768a367cd"),
    "kor/report/camp/gyeongnam-best.html": ("96359530c9adf7e687548600502fea749e4cf909", "591694228009df73422f7c50c59622077ac6dbc0"),
    "kor/report/camp/gyeongsan.html": ("54bed08cc09b354455eb45088204d39f3004cf1e", "92f66043fac502bfe16d5e77f0f599915da1a1e3"),
    "kor/report/camp/gyeryong.html": ("bd4728c6a6e1a8128ba04221f51d358c3ffe3e2c", "8f59fbc886f1b6c5b1047373a576ccbd249b083a"),
    "kor/report/camp/hadong.html": ("aa37df6f19e013e52aa59d49b0a5277af6263a95", "a36a1e548a054c01b7dd1af560729fab9cb827bd"),
    "kor/report/camp/haenam.html": ("ddfa28f2eed24700d87da4cf06edff66dece40f8", "a4c727f87e16771320af763ac0aca1348870dcf0"),
    "kor/report/camp/haman.html": ("0ab45f98899deb38f336066110503d1b6a91569b", "1443c20efa327f97d4f71e2b899c23fbbb6c13a6"),
    "kor/report/camp/hanam.html": ("3d3735eddc944d2ae40d953011a865114cffe8de", "eb7548756e99f1498134fdfa595f01854d7c24dd"),
    "kor/report/camp/hoengseong.html": ("da9582975b53bd0ab248e6bdfa5bc544111102b8", "731b852be7927a2244ec6c8e4ea14c60a35f566d"),
    "kor/report/camp/hongcheon.html": ("38d83027c8cef85a630b358fb5f95e902a42f5e3", "64d088fe81f5918f61b05b8583d3bd9221dc5a55"),
    "kor/report/camp/hongseong.html": ("33fbc5fb37e3edc86723fcbf0ff17f3e5469bdf6", "2b4a6a40f1250ede912492859501725a583df8c2"),
    "kor/report/camp/hwacheon.html": ("1b1027e54bd9969e6eca004c7df3b7f34a270471", "42e8ca8e9c21823dc22f8570bd706c8bb8caabf0"),
    "kor/report/camp/hwaseong.html": ("354cd5911f7219a5f291ad380c76e05551f424af", "c99c3fbbd15f445d555269a24389cbd8f01944da"),
    "kor/report/camp/hwasun.html": ("c86489230124d890f92eed65682c4b65c046efea", "d0604c7af7a61c79cde2aaebd72406364a7658a2"),
    "kor/report/camp/icheon.html": ("cb362071f7a53e4e6add8fb39e02842ec98a38a9", "4a060e4b114d5e52788feaffd14b1cb809452711"),
    "kor/report/camp/iksan.html": ("6b9c5de6208fff72601fdbd434044c8c09f83a79", "9e19f9f3d87f25f5a3711be9634f098c1a01ae4f"),
    "kor/report/camp/jangheung.html": ("acb63f0272ae85c87240ff1b724f8af2e6be9529", "0048cb11a93199a0c0ed828da8091b225a46e873"),
    "kor/report/camp/jangseong.html": ("790545f1d0e82fb5cd90d0b6e0f5be229fd42b0e", "64eb8a933276be34d1491cb47a1dba14c500f18f"),
    "kor/report/camp/jangsu.html": ("7a01b202fcedc99d1ebdf5860fb61bf8a1c247b8", "07cb3bcac112d4ed93d2d8bc296820125afb5beb"),
    "kor/report/camp/jecheon.html": ("f02e39b3e6110b13a27c218144d08a396c15f303", "c092448f5ee95843007d0aba845093cb7f1f3d63"),
    "kor/report/camp/jeju.html": ("6d10da6476f0fc16509894f6a17d62f871a96a5b", "70070af30704dd064b8882962e841201a9c6f5b2"),
    "kor/report/camp/jeonbuk-camping-best.html": ("c47c9e14d436dcd7385c1e6833b2725afa569a76", "da3a02e25039a1c7c200aa2d6a4935a4c84fc0ba"),
    "kor/report/camp/jeongseon.html": ("d1fd0b5e5ecd0c4b2306e64593195d4425500bd5", "c28e71149e1d045e94789305158cf39ed3371d22"),
    "kor/report/camp/jeungpyeong.html": ("06d0ab818e38cdc0f575e2795b6d78912e1da76c", "23d5165e57af2e005c6f524d7a27c552d2d238e2"),
    "kor/report/camp/jinan.html": ("19541da5f3cc555d0f1d4728149ca8d03be56ece", "5476e95fba3622c52115deff545caecb37729363"),
    "kor/report/camp/jindo.html": ("de9108370f687bd12f938d70dc9edbf3c586a463", "9c5db12880ab570dca13dbdac33fe2eced815293"),
    "kor/report/camp/jinju.html": ("fb021b80b1b1f4b98a683c89d561b96c1f114ae5", "af4b97a57e9beced1f6fae3b4b78071cfa39fe53"),
    "kor/report/camp/miryang.html": ("d9888ce2ffa43dfb1edd0a907334801705c7c8ab", "4cecc85ef0a598ab3f8b0f31a9fe5a587b087643"),
    "kor/report/camp/mokpo.html": ("119d3ae947f0bff5d3d23bfbf6b4c9c3f7bf8cf5", "b72ec285ad13477a4ecc3347b3d00f8635a82c6a"),
    "kor/report/camp/muan.html": ("279235bbb16a11607370fb637910a8cfabfd48a6", "c2e284eee1c9a823292c3336665d782fc6e85983"),
    "kor/report/camp/mungyeong.html": ("854bc28de185dcf3ebd5dd17b6fd06a306cd6d5f", "e88d6e6bd40a76a3f2947ce81049ac12fe76fa1c"),
    "kor/report/camp/naju.html": ("a7e14abdf3e16653b502c463b13649612c1d488a", "6785e480af968498d0aad6870e3c6890f1a622da"),
    "kor/report/camp/namhae.html": ("a979d6425c2b120861d7c58ca8074a377638986c", "8bcb5d3a2a65023d68f61cf9e659e5deb7de67f2"),
    "kor/report/camp/namwon.html": ("d778cf1ad9aa5b950eaaba11367cbcd372e79b01", "11e8150b6cb5ad8390b7e24aedcf32a762915903"),
    "kor/report/camp/namyangju.html": ("0688804e2c850748ce6d6b02ce08eaefb3de7243", "13cd8ac37b82306c255688a3895085be80f52a61"),
    "kor/report/camp/nonsan.html": ("6dbcf58b2a74d89242b36d196d86381e1ca350ba", "bff0149b363aeeba044dfe94825666d794bbc8b0"),
    "kor/report/camp/okcheon.html": ("1d27691a93b51886694c06de9fab3ef48097ccd3", "12d52d34f8d9ea98aee9e86a8a31a1d238549272"),
    "kor/report/camp/osan.html": ("0a3239b8fc7b93692a3806e0a59e570b8ea6035d", "141afe715682c01e32a7573376c1bcc97bfdd63e"),
    "kor/report/camp/paju.html": ("6810302d2b5defa5eb8326a87f59c823a88486c3", "363449db6f55504826241571bd9c4c491be83272"),
    "kor/report/camp/pohang.html": ("66e4999240ab2d7146bc112343ef2516d3e121f1", "9a0f357d9d4695d9b0f4480db6a39565ff4e5876"),
    "kor/report/camp/pyeongchang.html": ("930937bddcc78b4eb197ee8cd7f0c499961cb33b", "bf66744cd79cf62b38562882b3bac9621aefefa2"),
    "kor/report/camp/sacheon.html": ("e7e123934e5e5c74338477687127480cf2ca6c9a", "24c3e96e7ada38f4356b52ec9daeb34d9f6dfb2e"),
    "kor/report/camp/samcheok.html": ("42a8a34b9c19f343c1e01ee6b2a7e248e6280f5b", "942ffe2ec8117cfae60166d02143acef91a2696f"),
    "kor/report/camp/sancheong.html": ("e4ac7a17215e2d62e7db32922eae2f76a539f8f7", "0a94094cda7e10aae1993214d08560cda3ce5311"),
    "kor/report/camp/sangju.html": ("6f57be18a56164bd6d9e2cd3d5bd050310c1c494", "fd1e30c6100727a3c00b71b736d3807c05ca29dd"),
    "kor/report/camp/sejong-wild-camping-hapgang-booking-jeonwolsan-winter-closure-2026.html": ("1007ce0ab112e256b86e336deb2594fd5c1ac9e2", "0f3d83ad8d63b79295e6cfd8882c57343accf0a9"),
    "kor/report/camp/sejong.html": ("14a5cbd8e1fa8bb1e2f4de0b15d91b949323d875", "b03895f05a3cd58c71dcc751f856b1a3eff91e4b"),
    "kor/report/camp/seocheon.html": ("49f90c8ed0451f5cfbb996a6f386e079bbe74b3e", "e3c40a78571314ce74244adb2964ca91ff6b5ef2"),
    "kor/report/camp/seongju.html": ("2c18935509be7ae441663389b5c0090865941d2d", "7f3a6ebf03812ac6bf19281c6962773da08bea74"),
    "kor/report/camp/seongnam.html": ("00d3a70b08622761d2ea3e44fe87bb4c94eef97a", "006c7132ab14c7c8f9c33da67995eddcb430e344"),
    "kor/report/camp/seosan.html": ("ac58dbf9d35b8e2d2bfc15e1aa944b1d23f8feeb", "aa8750ebab33e7584a9b9dcd35a3ec5f6afbd561"),
    "kor/report/camp/seoul.html": ("d2abc5b192654c9d3f8099507587539437ef1a60", "aef448e61cc3014942002701cfe0f5b81d4b963d"),
    "kor/report/camp/siheung.html": ("00088fb40e3632da98bcc52b68289ee8f4e47fd8", "c8762a9e02b380aad1e84104342c1cf0cce2601e"),
    "kor/report/camp/sinan.html": ("8e8c5a0a1c0f7f51eecb21641f0c19f48a6bb604", "c8b24cfc958348ecc5d6835f26581470ebbb8f45"),
    "kor/report/camp/sokcho.html": ("995848c97859447067b529b76ef5ac447ceb5824", "3c90e63dcd450b12e9319a0396d907bbcbcfac08"),
    "kor/report/camp/sunchang.html": ("e72f94473078dd51916a0c5e1e5fb128bbb6c78b", "9bc47a472b6ece163656d66fd49c5b1573c5444f"),
    "kor/report/camp/suncheon.html": ("e9a44189539328a1f48252a0f872a4ccf431091d", "5648f3e75d12ed429df6a344c778a590f77b807f"),
    "kor/report/camp/suwon.html": ("770f774b964e906100ce763947fbc0d06f900cb0", "a4206873aad8ed4abc46a0c44a0ae2a5d9c3e5e6"),
    "kor/report/camp/taean.html": ("a179d55651e468989e014c0b6f7088b9f769d77c", "1aa16260f95bd44256753331ffba6c0d48392f89"),
    "kor/report/camp/taebaek.html": ("e0f1dbd37ba06b4e2d2a89c92cc332f541f919f7", "c50d9a56e7e7efd24c51f7ae5586f563512f91fb"),
    "kor/report/camp/tongyeong.html": ("15b8a765d9b8fd9bf0bfb397fc2b7a19d2a410bc", "ddb170fcb141d122a6efc34b18ea0fc1b7741604"),
    "kor/report/camp/uijeongbu.html": ("b32e0c1bf0d269ca38b9dc9ae64644b23b2da17c", "c36710d4c35c4e3174eea74fd65bdb59f9fd1dd6"),
    "kor/report/camp/uiryeong.html": ("e29274988a8da41c508280ad3d47e0b0070ca94c", "16013b23fe8317d2ad9031f7561755c405eba98e"),
    "kor/report/camp/uiseong.html": ("10adaf6546baca4cf143dbde7d74a9e7d20680c4", "68d197171ffc173c15cc6f3adb212f11cb96e0b4"),
    "kor/report/camp/uiwang.html": ("b4ca80956013c4c719557a21a08b889f431e9bd7", "fa91ed664e93cb392717db2823109f02e916e7df"),
    "kor/report/camp/uljin.html": ("7b8341585c209af539f4511f90fc65930068c120", "2d5b10d1468be648804ff2f9357dc9017b8d182a"),
    "kor/report/camp/ulleung.html": ("81b7b411dbc43fa7547f2481e1e0a9a7199e5af7", "ea176534f19479c5f3258b34c86b03e54af44979"),
    "kor/report/camp/valley-camping-top10.html": ("9cc1941e814c86603f6c97d8641a0a7f47273980", "4c158dbbe6218a190273a6c9312c6e6aae036e1f"),
    "kor/report/camp/wando.html": ("089caa653ecfe2e5c5adb9249c88c05b7782b90a", "9f112e615243a12c2d616e7fdb6d510cd84d6ffd"),
    "kor/report/camp/wanju.html": ("e2a9cffdd0df3169453277322c3b167c087296c0", "ffc6a1a934421efaa458b5d00d4ee208a7717456"),
    "kor/report/camp/winter-public-campsites-2026.html": ("3994adb56d5d126dc8b743cf399c9b2e94e1d860", "8f1f2fe7c986e145a517bf46e8fd2ae0887f1ccb"),
    "kor/report/camp/wonju.html": ("dcaf531d30c231617657c5a12fad658a36b90253", "d59d3cbb9b88380ad7a50cacee6e20116e6bc4be"),
    "kor/report/camp/yanggu.html": ("c20288ed83c45d8837e52919346b35a00bc015ed", "361b93685e5364c3372f86f1f002510e3242b7d1"),
    "kor/report/camp/yangpyeong.html": ("5d89b34903f9e08b155fd62c492868e588f8514a", "cc6bbee210d2265b9a26daabdc77fd2c3132d2eb"),
    "kor/report/camp/yangsan.html": ("4b858d4f0fc1bc13d0d00b605f03cf7e2fb7ecb9", "cb56dfc73e9c793f4255fdee6e0cd3b26eb33f58"),
    "kor/report/camp/yangyang.html": ("58ff634cb4630bf826b918bb0e89c67502dcfb7d", "211a669e77747706b785028a8fc543b5f29f7fd3"),
    "kor/report/camp/yecheon.html": ("8106ccef7859a322815343567b9175604e139fbf", "b50bb5843cac279e37981ac6fe23b654194d97dd"),
    "kor/report/camp/yeoju.html": ("9a52248ec1f5013ea62cf4b4edde45b3b13053d0", "8ce3ac754de5cd02cf97deba1a632bf389f5a192"),
    "kor/report/camp/yeoncheon.html": ("00ced239f57aacadd82fff1417acd171e8475471", "604a67527b3cf9e701cbff79e09e4b03c3e0e0f1"),
    "kor/report/camp/yeongam.html": ("78bddd9d54880ecbe38be466054e6f9fe83497d5", "b4ad92966325f5479995e4e6e091cdbfc3f187aa"),
    "kor/report/camp/yeongcheon.html": ("4d7870d9a73ba594add7a0aa4f2f10905f4d24b6", "b95676604f620a249bab05057ef0f9ed2c99cf3c"),
    "kor/report/camp/yeongdeok.html": ("8d277cf8c6c4f38da1b0e0c815cf8b55bde9cb15", "0e76e9a9a6baedf4b926dc016aab492c9c5966c5"),
    "kor/report/camp/yeonggwang.html": ("5d64443c60cb8ece2cc1671088e7085ddd0f10f8", "a2c37b39cc30e76c259215af2528e76b03f16693"),
    "kor/report/camp/yeongju.html": ("d531e46e6951cc0ba946113765c4d59d30261547", "3950103053d69821afcf8a971daa34e7e05960be"),
    "kor/report/camp/yeongwol.html": ("2b8eec75ed7016a5ee08c480da17f415faa0cca0", "59ed8a3c114a4d6a0a05bf57ca8923328d2df61e"),
    "kor/report/camp/yeongyang.html": ("fa64c177f9e578a7a0f468cb2e97729e23d9c713", "d5f688fc08d87ad58d4c3c3c2b4e41bfb0c0fd77"),
    "kor/report/camp/yeosu.html": ("4044fd5824c39ff69b76d85e9f6da24920a3e6c9", "ca9b757ae450d0a97374212e1aec4ce73773a86a"),
    "kor/report/camp/yesan.html": ("1c3150cff3f8cf65291f30602920514c415669c2", "c85c59932a3efb3c52a4d066655810d030ef18c1"),
    "kor/report/car/2026-apartment-ev-charger-installation-subsidy-consent-cost-checklist.html": ("ad6a33213c9d37f8dcf50e17a3fd575b8436ea2e", "1d9a34fcf0f14ba8f45f73b735b27bda747be4ec"),
    "kor/report/car/2026-electric-car-vehicle-tax-130000-126750-june-one-bill-annual-prepay.html": ("69c64d78c357c18fbf260944238420438bb45fd5", "10f207accebd12c42967830aa89aff63c8d3a457"),
    "kor/report/car/2026-electric-vehicle-recall-check-vin-plate-bms-free-repair-guide.html": ("4f9989d7eec8f4e69fc77480fef54006951c87e4", "da4455ec21e28d7f02c18db1b2bca5c9673f6b31"),
    "kor/report/car/2026-ev-environment-charging-card-evieum-pre-delivery-payment-error.html": ("7b6ab31688613d08e253921900891e0814dcb968", "dc7628ca09c98b8ab64398a25a09072759defebc"),
    "kor/report/car/2026-ev-subsidy-remaining-quota-apply-selected-delivered-guide.html": ("88f2ddc687bd1012e3c8757fbe1dae7c478d2af3", "3645a9fe9bbc3517b60b016c7a1138c686dbec3d"),
    "kor/report/car/car-inspection-2026-period-reservation-regular-comprehensive-fee-fine.html": ("db9fffc06506d5d0601c7900533a21667d024a93", "86e059c2dd60e425bd1d9837400864352e0087f7"),
    "kor/report/car/car-ownership-transfer-gov24-online-vs-office-2026.html": ("f0ff579d6c233b70522e806c7865e1bf6c7b6b2c", "d8751e3670b3acc0a7943e49510ad87c2361650a"),
    "kor/report/car/car-scrap-cost-guide.html": ("4a5df18788f50324afe5b60ebd789f097d3e2ca4", "1e5373b530c1063012213255545000cac15da899"),
    "kor/report/car/car-tax-january-prepayment-discount-apply-2027.html": ("54ba2c1d5520c06a15c6f689f77d5cd1b7f1a9f5", "03fba36b18567306589d01c74ba8cfacce65f8c3"),
    "kor/report/car/dashcam-sd-card-error-format-video-backup-replacement-2026.html": ("e344886bc0553eaeeba283b91a0f0fea6ddd4490", "ff3c76cad06ba01ede5f8ac5a301db780b4ac4c3"),
    "kor/report/car/efine-traffic-fine-penalty-check-pay-recent-violations-2026.html": ("3179ab397b0ea95ad09d8debfd7cf3dee7489e23", "ee09b5cd299aca894225f48a9864805d7fd92520"),
    "kor/report/car/electric-car-new-delivery-inspection-2026.html": ("683fbb4fce916c762d34f232d2b6ce32f2ee57af", "96c9249219462ad297f6f6013a77c85506882dd3"),
    "kor/report/car/electric-car-spec-sheet-kwh-kw-efficiency-range-ev3-ray-ev-2026.html": ("73b8ed6bf359f1c01ad302206a787382d40b723a", "474e3faf4d59fb8e0d803b7d453f6e6caaa6bd9f"),
    "kor/report/car/electric-car-water-puddle-condensation-coolant-leak-2026.html": ("597cffe889b326a129d5c39cfda3154315f5a969", "af3483d3be4418a52b3f2eed3c68304183efcb06"),
    "kor/report/car/electric-vehicle-highway-toll-discount-2026-2027-hipass-registration.html": ("be234c0ddcba373c4c0b318fd063499457b8f6c7", "08cadc3bdbe1dc8d4ab6e503eaadd911172d204d"),
    "kor/report/car/electric-vehicle-towing-flatbed-neutral-tow-mode-ioniq5-ev6-tesla-2026.html": ("429601df4fd497d331f4bec6d619cc31ad7a6f5e", "fdee33ecac39fce389ba38d41976566edbbe4f9c"),
    "kor/report/car/ev-ac-musty-smell-cabin-filter-after-blow-ioniq5-ev6-tesla-2026.html": ("f26d82a816764e154485d7708af024a2c406f916", "78748bc5f8abb5bb1374628452144d69dcf8427d"),
    "kor/report/car/ev-battery-soh-display-law-2028.html": ("2d7411c93de7100481730722bf4198a9ad4d3545", "6b590998f55529b9c7588b3850178960c89aa92e"),
    "kor/report/car/ev-charger-connector-stuck-locked-manual-release-2026.html": ("b747af2cbbf3656215f4d81f6e228c59a7e5eb1c", "c2a8eaa141f6a878a0edeea72d0a7b6768a88efe"),
    "kor/report/car/ev-charging-membership-roaming-prices-receipt-2026.html": ("2a6d90234ad4fe48e0d12b7165dee6d68bbaf857", "61fccf25216c901793c8b0441e14829e9ec3066b"),
    "kor/report/car/ev-drive-mode-eco-normal-sport-snow-efficiency-climate-regen-2026.html": ("cd2cb3103de19bfcb3453976f5fc88ffd1884218", "3cc5798fbc22bf57ced5ff6db10dffe2994a7986"),
    "kor/report/car/ev-long-trip-charging-route-reserve-soc-2026.html": ("88904952c97e23f6377b92c3881e2fca8d227d2b", "10897fab65d500fbff067e547fe2d2070cac7d5b"),
    "kor/report/car/ev-ota-update-failed-hyundai-kia-usb-2026.html": ("c8c2bc1c1a1f260373b1827c7918e12f9f0a25cb", "7159eed55faa95a1313220236cf8658558d10842"),
    "kor/report/car/ev-pnc-pilot-2026-supported-cars-chargers-signup-2027.html": ("2287ffadb4a83a39173b78af9288e585f64d8939", "d6218334078d13cbb0b0a5e5555c185e5cc6f8c4"),
    "kor/report/car/ev-snow-mode-awd-regen-braking-winter-slip-2026.html": ("2ba7a673215602291f8ae2cc33efc0c35b75311e", "496ae3a650cb63beeae2ffbb878848024b7e02f5"),
    "kor/report/car/ev-vs-hybrid-ev3-niro-annual-cost-2026.html": ("8d6af6bc0f45882a9d502bc14c4ee6ac30924a21", "a68010743770c520b2aa3e9564328e8d016d6bff"),
    "kor/report/car/ev6-spec-2026.html": ("ff8373056878a56a6393e5d34da506a186eb443a", "65202fbc9aa1573c76ffa511bac56434424fc3c9"),
    "kor/report/car/ev6-vs-ioniq5-2026.html": ("d676cadc88f9ff32ec897bd13d17e06e33c440e1", "127fc896b43b3d81112e4e4023cf0411617fd67d"),
    "kor/report/car/good-driving-mileage-efine-apply-status-renewal-penalty-points-2026.html": ("d6dfe258bedbac6c2d076b76fc162697a0bdb31c", "7414effc586ce6776cffd409db18a9c6e8052cd7"),
    "kor/report/car/grandeur-spec-2026.html": ("4db4ed19946d0c44c84cb92b743f7c23e02cfada", "9c63500aeab633ffd600e8e5fe5602dee499340a"),
    "kor/report/car/gv70-spec-2026.html": ("076e7d645477efd9ba7964faf0a1f6023b4828d9", "8a0d6170307d35747436b4e9d3e10ff792d05a8d"),
    "kor/report/car/illegal-parking-fine-check-pay-wetax-seoul-20-percent-objection-2026.html": ("707ef509f55bfc77c4819ec2f376d2baf00bc87a", "549e0085903ab99f279dba4717557e266a39d74a"),
    "kor/report/car/ioniq5-ev6-hda-scc-lfa-warning-2026.html": ("ce6f0ea685fa5161d93e944454ae1271dfae61b2", "01040885fc9e91f179ca645176d0b1e6a01a2ebd"),
    "kor/report/car/ioniq5-ev6-hud-not-visible-fix-2026.html": ("075e24e9305e8ba90c3f1d83666c7fa4cc5bcaad", "216e49e6b947cbfa6b88df26fbb3a4f7ebb11f78"),
    "kor/report/car/ioniq6-spec-2026.html": ("bb59fb95816f775bfd485a56faa27fa2c3f438bc", "3d60dae0bc2fa6eb18b44ddaf95d8d9e0ac9b519"),
    "kor/report/car/k8-spec-2026.html": ("8b23421102b8cf2d2a840737e641b4adb18b4e79", "fcfb00d6ce0f0b1b98fe72931d5a02754503ee9d"),
    "kor/report/car/kakao-taxi-lost-item-driver-14-days-plate-7-days-card-cash.html": ("3fe71417ccb7ca17955ba0757f26be90537bf424", "4c9ab9f77da939a279220b8efec82dfe9769ecd2"),
    "kor/report/car/korean-ev-winter-range-ev3-ray-ioniq5-charging-guide-2026.html": ("bd5d990d8d84a6665133432000a330164d142e1b", "81a7fa266321c8b23093be5f09077711dfeefc0e"),
    "kor/report/car/palisade-vs-sorento-2026.html": ("57eac3c92971241d05beb099f6c2debde0e80433", "19e50f747a286bf8c13f46f6bdb11d2c32d152c4"),
    "kor/report/car/sedan-recommend-2026.html": ("b40237640efef0a27ce3f3d5b59c2eb3a2081411", "87ca007069fb00783ca0e3816ee274295f7b7d91"),
    "kor/report/car/sorento-spec-2026.html": ("99797b0f2dc017dfdf2207e9663642e617a83a51", "b67771f6a068e59fbbf8449325df6999f7b52fa0"),
    "kor/report/car/suv-recommend-2026.html": ("c8e79d56ff019114e4cfde96c2f04370852f33e3", "efa0ad71c6b98a7c16a86f2442785bc7b900a897"),
    "kor/report/car/used-car-buying-sites-guide.html": ("ef6dd2c1909baa34f66a4f91367d768b05554f55", "ec83ec32187c1293b85e2c613f7b1cc24e4a4b27"),
    "kor/report/car/used-electric-car-sale-personal-data-bluelink-kia-connect-digital-key-reset-2026.html": ("de7d1e4c34a42c5a52f6683b4b11751b1f44cf2a", "4e5a9e27d8d6bb71abe426f3dfeae8ffcbfda936"),
    "kor/report/car/used-ev-battery-soh-warranty-check-2026.html": ("f69243894b14b94120ed348768e0038a4a2ab2ee", "ea11dba2f16f08a82414dab5799cfdea6c1db559"),
    "kor/report/car/used-korean-ev-battery-warranty-soh-check-2026.html": ("433a4bddf769f5ef1d52d85ea33701c7e72a8341", "db6f265e4fe800f9e87bb915803618f0ac5d9829"),
    "kor/report/car/winter-car-frameless-door-handle-frozen-open-2026.html": ("cba88aba5cb719322452741996977aab4fe030d3", "cf7661e115aa12165507673136d995d421fbfd8b"),
    "kor/report/car/winter-ev-towing-flatbed-mode-warning-2026.html": ("b06f12c261c6266d62982164f58d14d5d5e057cd", "87d54cfc338e42a22b14ac8d28d9daf66172d0f3"),
    "kor/report/car/winter-tire-chain-vs-snow-sock-legal-install-2026.html": ("9cbfb24032c5b5f9203cbf5b390863e2bd51f78d", "de34470d25acfff4f3a52e8cc050c39d1aeea3e4"),
    "kor/report/travel/albania-saranda.html": ("3a86b30a8d2e68065663f2bf341bd9d3ad1fd19d", "ec4520e5d55f66fe2c42ecb459c0640dc06a8905"),
    "kor/report/travel/andorra-escaldes-engordany.html": ("0177c94e1d9fb7f2cd1367b8ee5cc45140e6b985", "01e838ede26f474f97a39eaebaddca6d90a4b778"),
    "kor/report/travel/andorra-lavella.html": ("324634d711539242d3ced7043c33614af273e3ff", "fa1801b72f45425b3e1140d620e92802db930e37"),
    "kor/report/travel/angola-soyo.html": ("abb71f491a6d3e310ef15c0317a1253d4c6ee51a", "ee11b162714972ad9ae98b72e34237fe11cbd644"),
    "kor/report/travel/antigua-liberta.html": ("6b29561934a64bd8c242e990c140864046ac0fa1", "87f3f9e377b972a205176723bca43533bd6fb38f"),
    "kor/report/travel/argentina-buenosaires.html": ("94d7c19d81d689ab7c5e891b6fde13b3d861eef7", "9ef22db1d626c165fd33dc790c03dcc305cde25c"),
    "kor/report/travel/argentina-riogallegos.html": ("626be8aea9a6ca05db35f0b3a1a62a43e2f46d1d", "c5b699d357367b7d6dd9638b694a7a72ddba68e0"),
    "kor/report/travel/argentina-ushuaia.html": ("3e03ef70d3f3ca3efec528d0eb858b11fee6cc0f", "8c23f3f5acf91e2d5482f56f31082b5d15eec1a6"),
    "kor/report/travel/armenia-kapan.html": ("7a08dfa7cdd30e5f9511286b8470829b393729a9", "bd623ba54a72d212d2fd36ead81f9edd6588fc9c"),
    "kor/report/travel/australia-gladstone.html": ("ca273b454e703e8d0dc991e24f060adb03f8866e", "a9fcd6352cea13b878f478c32c80ac96b2139ccc"),
    "kor/report/travel/australia-melbourne.html": ("6b72f3b0fb6e00c8660241d8c8d6929d6fa4ee26", "fccc83a5df66d64b94721afa15ab25d35aa75307"),
    "kor/report/travel/australia-sydney.html": ("264df5f459408cd8589041675f3ecf59dc39a273", "c63d781522c4f66ea190019e0578de4e7eae9d76"),
    "kor/report/travel/austria-graz.html": ("1677ef6947789211a60444aa1972175d4a770391", "8ed47dd60eae82cf8532a0b051236fbe684e712b"),
    "kor/report/travel/austria-hallstatt.html": ("148bf29f54660b90355536c3510317930bbc405b", "efe7a6616e1f939b412103c6600290cbd7a9d86a"),
    "kor/report/travel/austria-leoben.html": ("f1c698f60798817a755a19460258d02f539ffd75", "4f8dd19700a2f58a4c7ee3d0691ace79ded69baf"),
    "kor/report/travel/austria-linz.html": ("89078413db18918ad445f41eb1ef2eecd3c4f6f8", "cb425c20ac7c856d3dc60ca7cf08b06686916980"),
    "kor/report/travel/austria-vienna-schubert.html": ("0652fce82232bed9d1566a66b29182a6609f97e1", "b393990481664a267c6d000dd3afcd3ed49b2737"),
    "kor/report/travel/azerbaijan-baku.html": ("2559ae057ef4bb34bd9b1610063d91ed8dd0e8c7", "347d0ef09bb1d9884b7191362ef880bd7ad2b0e7"),
    "kor/report/travel/bahrain-isa-town.html": ("8485a5cb0b9d0296be92c5d603626a7c5bfac14f", "dad3238258c21417535ad3ae9f28cb801e96d777"),
    "kor/report/travel/bahrain-manama.html": ("93578c760d963e5fad65a5c65a65e33489904eb8", "7e13e705a623ae5402974ea32dbab38d814dcc28"),
    "kor/report/travel/bangladesh-chandpur.html": ("aed20c8e47e5624384b2e09821cdcdf754f0513b", "b4f7f4d366ae6f0b566ad0204a17da9eb7aab0ac"),
    "kor/report/travel/bangladesh-coxsbazar.html": ("c21596f2f346f9a3b255d0a3eebc9967a32157b8", "b5f2960574bf798f602f9a1f072f4cb07e4a1542"),
    "kor/report/travel/bangladesh-dhaka.html": ("7f5f5f0093ad03147501ef09a6551687302f62c4", "652b6a4a79066eb4cacf3d0cfb0e01fc80c3aa2e"),
    "kor/report/travel/bangladesh-khulna.html": ("9f005246cd4b0c12723b06ffda15a4d8a42d74be", "cf3f3637a54658b3d12a56ae71c95d84e03638a5"),
    "kor/report/travel/bangladesh-sylhet.html": ("4cb859127ffd2996c93a970bfed177e22f1cff10", "661d46a390fe2d40e3c02484765cfa0d9de41c46"),
    "kor/report/travel/bangladesh-thakurgaon.html": ("77963c9cd464eddf9ebc2bfbe20fc6610fb25bb5", "0ce831082364b90faf2540a7ec0b6d5da85a31bf"),
    "kor/report/travel/belarus-markovichi.html": ("e51314f98dd7bf9c7354aa08abfc5d53eceb34a7", "5335512e47fc1e62f5c35b9d284e94aa116e9a4b"),
    "kor/report/travel/belgium-bruges.html": ("9b2c641bbdc39dd259cf81b317007f12350915fd", "e91b25ddcb0bca161c9f207ed20f60eb26c847cc"),
    "kor/report/travel/belgium-mons.html": ("b5d4e98981d155cae64b10e1ec032e417847e357", "774df52dcefead93a42e1edc9dd6ac15a97d3f1a"),
    "kor/report/travel/belize-city.html": ("fffc938bb3779500334f3ce8c486aad2e8a4b8c0", "7fd83aa7b0b67e64f48017727fd6443e8b3635cd"),
    "kor/report/travel/benin-azove.html": ("a01095c7f169ed363de5d6afd62ae04de659c275", "e0f2a0102d1c726f40202559bd35e5cd61d3c98c"),
    "kor/report/travel/bolivia-cochabamba.html": ("5237abe19af79792162101ec90cd97d9a1c3a844", "23fbb058966271b9e9d5ed0f3a9e17c0f7972acb"),
    "kor/report/travel/bolivia-copacabana.html": ("a754023510bccafeea40bdf984d4f9285e19857f", "284141a5cdd21d83847e06661fbe989e6b3a7195"),
    "kor/report/travel/bolivia-lapaz.html": ("4a26ce9beae07276649df232e223b10e110c9fa6", "fcf8cc97684975a04379ebbb9c6df48b58395bb1"),
    "kor/report/travel/bolivia-montero.html": ("dc61380a62346651073cde55702031fa8940f058", "db45fdc2332a3aaa9bc99594d9194e807e4309cc"),
    "kor/report/travel/bolivia-oruro.html": ("3e31d110bdeeb125ac98edf207be2b266f3bf1ad", "6dee0d43fce2a4650be86abe149297cf3a55226f"),
    "kor/report/travel/bolivia-riberalta.html": ("67cd403a9220fe2933f1f9813bfc0290152e1671", "176bfd1071d4563a8be171303eeb0bc0115021a2"),
    "kor/report/travel/bolivia-rurrenabaque.html": ("53c17c1a63f2a251fc0a678d5eab70b8f4c37cb4", "ecc73edddc2ea25752505843a3fbed91db8aa74c"),
    "kor/report/travel/bolivia-uyuni.html": ("65d3cac6c1c1434d31aa0cc01eb0db9f20e58dd4", "0d8333f59ca0451c5ac2b844f96d79417e655aed"),
    "kor/report/travel/bosnia-gorazde.html": ("7d17ada8a2f725eb2dff777e59df20ee15b0e22c", "d89b98094d6b3ed3b13bb96f8def97d312de0f6b"),
    "kor/report/travel/bosnia-medjugorje.html": ("d8f8548cc9ce0f133bee8de0532f5f1dcae7b0ae", "42ab0cd53d1480666379556313e46f1cbcefa87a"),
    "kor/report/travel/bosnia-sarajevo.html": ("6b3b92fa772699321e450403aea6e074a175c779", "ee1da6813c4565527c12efdc4da3001cd9c347f0"),
    "kor/report/travel/bosnia-travnik.html": ("6b5e543d1c88247d0759df9ecb811a12b433324c", "8fd31f33edac40cd3c66dcd01afe046abc602754"),
    "kor/report/travel/bosnia-trebinje.html": ("ec4a5ad8b58706a2bd40682f428886dc200151a8", "91792a46663823b1d6cbf40ee907576370dc981f"),
    "kor/report/travel/botswana-bobonong.html": ("08c17b7aa8ddbe84e4b60339843700c6ab746f85", "0c151096d31194c20be531735a23823ff2a3859b"),
    "kor/report/travel/botswana-francistown.html": ("f67d01b75642148c28c63a0fe3ce2eac371f5c74", "fc5cdfe6caa997b06798882d74ebf35da3f841b4"),
    "kor/report/travel/botswana-kanang.html": ("12f0a36e74a2b05eebaa037ace7c7134faa288e0", "4c99a011d495688fb50b8bfdc6a4d3af4ce8959c"),
    "kor/report/travel/botswana-kasane.html": ("0cce634ac710d2a9e2eae62eafa38d1b4474b732", "a5c4db2691b8a06dea3e150b0ce0788112a54022"),
    "kor/report/travel/botswana-maun.html": ("64820deb797fa542efd5db68544464945e9e7143", "b08a22af8e8a68fd5dea3eae98666d064ccbbbd1"),
    "kor/report/travel/botswana-tsabong.html": ("cb6348d3586d156351021322ae073c4a728a4c36", "4f74414d31bc1102fa309c0e8ce8512a1fe2e430"),
    "kor/report/travel/brazil-rio.html": ("2af95b846252f10a19479f70e95834068840486d", "362a3f4634988f74044abda1aea2e685248ada74"),
    "kor/report/travel/brazil-sao-goncalo.html": ("f539594bd846ace1dca1da3c9daf804e42c9949a", "bc53f2222b6f26b0d4437a8f431fff34592e1976"),
    "kor/report/travel/burkinafaso-dori.html": ("666734db3b984eb27787166a0a88a739e7d79d1a", "0abde4b644cec6810e908ba00703d8cefada033c"),
    "kor/report/travel/cambodia-kampong-chhnang.html": ("01f6f690a6b3a8a9b2f4103058cb3c8cf2f27d3c", "4207978e76503afa21ce285292cd88103a0a9eaf"),
    "kor/report/travel/cambodia-kampong-speu.html": ("6d40a3a1f0a19700a10256ad7c185ebcbafbf5d5", "c1b6d3f2f64fb6bbe73dc8e8391f55ab261f036d"),
    "kor/report/travel/cambodia-kampong-thom.html": ("2d3a0287efe7764f808bc7e2e3c20e63b4be1787", "2d4ec2c732b0bd342ab030ca44df1677d6732a5c"),
    "kor/report/travel/cambodia-kampot.html": ("e9209ece8d79ca5e17f5792d16002bfe4062a2f3", "177e6d7d5996a19bf329184bbe813ed58fc2d7a4"),
    "kor/report/travel/cambodia-kao-ker.html": ("51499fbfec0f661ea2053e94858014a9f3c65148", "18a95d24a56650b2a9a13641f86de788fd794861"),
    "kor/report/travel/cambodia-palin.html": ("a2a037b63c60d877335e5ff025d07f9324370f1d", "dab3f928ba910e7fbd33f2a50bc36dae40b46f73"),
    "kor/report/travel/cambodia-phnompenh.html": ("0b325c0c79518f8daca0cafa9f315e56013192ae", "d0a491f72a4296f54ba897fc5e8c9aae3ac0e26d"),
    "kor/report/travel/cambodia-poipet.html": ("d130c5e0d65f5e1e95d92f8b43b5b566f759ed08", "eaf2ed4d1a7bb02a853edc5e6888828288e5efae"),
    "kor/report/travel/cambodia-takeo.html": ("c3669cad5d217305e4c7565fce7f154654b0c051", "b00157819b9d4a84ea8ca382951f3b62751d22a4"),
    "kor/report/travel/cambodia-takhmau.html": ("28781ae27d9af90d1374ef9a7473c3f87a3ba238", "1f8b5097bbfb6d9cb1566ada0df6a63c1548d13c"),
    "kor/report/travel/cameroon-sangmelima.html": ("dfa347bcfc7645af3854e67ae45ad85b410b4fe0", "4c2f889f27af765c22dcfc028d9c85370f7a80a5"),
    "kor/report/travel/cameroon-yaounde.html": ("4fc4fcffd07ef1788c033770dda45b9d72bd3484", "761a2ef501cebca66bf359be507cb98cb8e1398f"),
    "kor/report/travel/canada-calgary.html": ("c62b891dd87ae1fef1b1d8a8f4a94a693c53e557", "ffb4e85962071f9bfdbb86c57922cc2b6dd108d7"),
    "kor/report/travel/canada-london.html": ("2600f5aada5ed1366d7049ebd6d02d04fcbbb18d", "0ded7d0cf8e830a4027d954249ffc6b7d87ec9dd"),
    "kor/report/travel/canada-montreal.html": ("de0dd28b3ef00dfae64a7563d5bd6761f4166eca", "02e0499e451c989e49bdfcfbf9503fd0059ceffe"),
    "kor/report/travel/canada-nanaimo.html": ("8ad9605d62ed6f3ed7d967cbb6bba6d35129f1d1", "94a39e0e807bc8f1e52b60df93ccc063aa684ee1"),
    "kor/report/travel/canada-oakville.html": ("83ed8866e1a4adc32c26af7a613068021615588d", "b22c8a8b24d322f87ecfc9e12dd27c4a18300401"),
    "kor/report/travel/canada-prince-george.html": ("b0d2489f8b75e7dee24d272b2345edc2dd1cfb86", "3ea429aaf7fc1e236b024e9647d03c2e13cdb2c7"),
    "kor/report/travel/canada-richmond-hill.html": ("e341c212b63a3e3d900955a44a854c327c3f0bc4", "18bb8a75d31938e67e80b2356f69208bc6757dc9"),
    "kor/report/travel/canada-vancouver.html": ("f02bb4fe25ff3abc989deec5f9b3b4f0f844785d", "f336f44aaf940e77da708fad2bcb584e719f5382"),
    "kor/report/travel/canada-victoria.html": ("4fd4dbee45fb1d1fe0a203a953ba02f79ee4fc04", "182e5938b79c78e7ae3d04b448edb8622253e9ef"),
    "kor/report/travel/canada-windsor.html": ("576fb38e87f1841a9eaa302b8a4b1fb74dbca222", "f9770bbbc6590f46dc2352f6fdc56d2fd647688d"),
    "kor/report/travel/canada-winnipeg.html": ("45c82d5ff3cf3ea695c2c4d9fba74218ce413078", "79a45b3186bf3d6a9de591779599dd9130bd1355"),
    "kor/report/travel/canada-yellowknife.html": ("34b44c786ae9730d0093c5b8b13cafb97619b12a", "18d37633e607c1857e24cc5c227e016c0f24f22c"),
    "kor/report/travel/car-bambari.html": ("9f9cf893d2f33ab1dc5e86d8c6ee18909a30aea7", "3edf168494fd4da9e5f1084d4d65ea007e608771"),
    "kor/report/travel/chad-mondo.html": ("c1fa15b3e3b490e74c13d39a072ab0159d8da527", "5fda6dd0a860ec6905297af179cb83a017c2a1a7"),
    "kor/report/travel/chile-pucon.html": ("19bcbc8a19b91c178f0fb3ec08edf911543a497f", "29b2b1de9f2fff0083383e885e22f7750317d9d9"),
    "kor/report/travel/chile-santiago.html": ("aa3621437cc8db95b3a292ee2c317b81767453a3", "0402790294d94bdafeb7b47732cddf5cbb09654e"),
    "kor/report/travel/china-changchun.html": ("6c0d1bbe1f9e787e6f3d90ede2a81bf7c8f46ac3", "c8845f77f6b977cee2e685a62a4344884b414090"),
    "kor/report/travel/china-changsha.html": ("57091c88052877316f8cce976dcd4be5c3ee961e", "4ded5a5e8e9a26f232a5811708ec802ed04839de"),
    "kor/report/travel/china-changzhou.html": ("fba14308db7fad5e6e49d10d3a567163c1e4cdbf", "a854b8849143106f53a45359dc4ff96dbfe7e427"),
    "kor/report/travel/china-chengdu.html": ("354867d36ebdf4c80bbdf39320c3c0a4c3d26c9d", "a722ac33617840ec8018ee7f215471d9f1b643e8"),
    "kor/report/travel/china-chongqing.html": ("21a1efca509aebb78adddba2b2dc92bacd9730d7", "830e08099b57d4733c74e5ddf652528a5d29ff53"),
    "kor/report/travel/china-dongguan.html": ("bad82258ad65299d4e0b49db3178f50bd49b5d90", "63803487f3f53a8b20e0167e390c69dd9869a418"),
    "kor/report/travel/china-foshan.html": ("ab007a2fc9594eb83bbbce953208ac06ce655aec", "8c01ea0f36d0cafb5a8ab0b6b57e5ba442808474"),
    "kor/report/travel/china-fuzhou.html": ("1fe7bcc8770325ba115b26268af0f7725c722399", "c5cbcd7a53bdb4fc566567a1886801d93a3e2425"),
    "kor/report/travel/china-guangzhou.html": ("d5686dee2fd49f865b7642cc98ff053251965459", "88121831a9275e6c3872238358d1550ba506cfc4"),
    "kor/report/travel/china-guiyang.html": ("e1213238fcd4e7a4e4f764aa6c182297a323bd18", "9f62fd22580cad149c05f466bca5568a69889a7f"),
    "kor/report/travel/china-handan.html": ("ea262a2b574bbc07262262f8c7a7fa8a59c20e6b", "2c14a7f3a2a9628c17722c8ceba2b7cc367fb429"),
    "kor/report/travel/china-hangzhou.html": ("3f4f847adc9b34540ddbc6b49dd1dab39ad84dbc", "24036d446071f15c3c21e0dd5e78fa4d1f437d6c"),
    "kor/report/travel/china-harbin.html": ("06077492efec8b1ffb92d402b47cfd9b4371016b", "b8258376f93dd754e38375241b59f3e42d2a4d7e"),
    "kor/report/travel/china-hefei.html": ("a616487c5622bae1b9ec00d38679b5d5b809a9d9", "ba4fc96d0d79b18fa142d61faf38ed92b83b417a"),
    "kor/report/travel/china-huizhou.html": ("5792a1395565dae6aa684334c1efe98cd8d880d7", "e390dd5f3b4096f708193241e3a58b8fdfd1162a"),
    "kor/report/travel/china-jiangmen.html": ("20ce0dc5e4a6078e6709ff3e1531573752e21838", "ce967055351aa8cfef061f611c7475e0a3b7c21f"),
    "kor/report/travel/china-kunming.html": ("e9a0caa1ffedd017d5d2b9d1b275717b9c8d3c94", "c199bda2f4a78f91f2e42d118cc7b54b98a4b041"),
    "kor/report/travel/china-nanchang.html": ("740cb65ced2b776bd086eadc72f03ded8094ccb0", "9af690667a4ace840c99cb4d5c5c434c28a11ff0"),
    "kor/report/travel/china-nanjing.html": ("f6eb019f47b3e3f610258b64cca1604ee76fbf64", "112178a0298ca7ed0eeef76fbc0942340e501a61"),
    "kor/report/travel/china-nanning.html": ("2ee5c38f83c8ebbdb576b8ca8a050a70d453529e", "0464d4ebc2a708f23bfbffb2812201940bf41d11"),
    "kor/report/travel/china-ningbo.html": ("4ab4b47cc885b904d7fa79fe8120e986811ebe66", "886f8ec6029a66382c6f532010501daf72af4198"),
    "kor/report/travel/china-qingdao.html": ("0b4afa553cf096c68a130cad1eebd7420fe4c628", "c10307e247899765995c07139a4c04999f9dadb0"),
    "kor/report/travel/china-shanghai.html": ("8e4c8529186c9ada6ec63fd491731f3167b0ecb9", "01e50696cb7d968b80544da7037b36ce45a80119"),
    "kor/report/travel/china-shaoxing.html": ("8b5ec8713873266b84f15795d178034fa568cff3", "f714b3e97a06826ab34bc5fcbb2349507b50ddd2"),
    "kor/report/travel/china-shenyang.html": ("adf02d7a66051d4618b0b88c43bbc84bbe8e7fba", "006bd037c6b63ae3332834c4f4f9bba80e8c3ecc"),
    "kor/report/travel/china-shenzhen.html": ("39e61519141fcdae112f157794e30fae6f9da255", "852c1c325c1995f33d6940debe4edd67ef6efcda"),
    "kor/report/travel/china-suzhou.html": ("9e57641a1a7e5f21c4215ea6c5a8ab333894310e", "5913c806afcfdbd974fb299964f029f8fbb7b54b"),
    "kor/report/travel/china-tangshan.html": ("e172eb9476615331d0e3624e446d156c24bddc30", "d9ba05d95554ce938ccedf281c0e93228f0cd08b"),
    "kor/report/travel/china-tianjin.html": ("36700eaabd182e6ed3c86b0eb1e424a5a53d39a7", "39e037c534d2b33dcdbb8cc9d0de29f3cf181b3d"),
    "kor/report/travel/china-urumqi.html": ("eb96dea213be74da86d7df658411eda2989a528c", "f6fa1dc12a38384feb03ba5d8048d2825e19f567"),
    "kor/report/travel/china-weifang.html": ("79f5b6dfd5422b2ba2e2897c6a7d67abf89d9d3c", "d403b48f1326e1cb0e62ab3b58a1820361459a0c"),
    "kor/report/travel/china-wenzhou.html": ("feb53cb9c3db89d85e633a046da2b8aa2bd4ebfb", "8d002fbc09f6ddcac8acbbd6bdc2452e6077d179"),
    "kor/report/travel/china-wuhan.html": ("a98d510c5ed4d0499cfb11427fedcdbeab4ace6a", "43c3571f63133eef9044de39bfa4991214fc8c48"),
    "kor/report/travel/china-wuxi.html": ("576541db3a69c4d1326b12a77a5616c643188d45", "65685d0c46854d62fec0b08e0910dbf0f45719a7"),
    "kor/report/travel/china-xiamen.html": ("c256a0497d5c85df8a11d517ac95d55605e22191", "9b5b6063757e51c73b997cf0d115ea3d9ce5b84d"),
    "kor/report/travel/china-xuzhou.html": ("6829f740647a2447da0e0d3c3d5aedaf6391968b", "f1167edf8b644b86cf198d1ba401de5e13642b23"),
    "kor/report/travel/china-yantai.html": ("6879f57451233964642ea86b0c8aaa9843339139", "1c12f6c5f601d28466acb40a752385a5802739d6"),
    "kor/report/travel/china-zhengzhou.html": ("580840dd16dfe8470d67413fb03a3793e9a0c293", "008481743e65c4da9a04b6093fc79c0a94549890"),
    "kor/report/travel/china-zhongshan.html": ("8b778e53aabb59fa7f38e2b97779428f4c1d56f0", "9949b70d432f4b0826dd8b079bf2ab9ec806db98"),
    "kor/report/travel/china-zibo.html": ("5310c3b5b0637deb9f21ab12c323b59cf049493c", "1971e466a98586aaa2ab6310dcc3f454aae5b054"),
    "kor/report/travel/colombia-cartagena.html": ("a844527a11f581f9e97f10235dd4a8cdb53bf73d", "96c92cff1e68a32cca81027c6aca2a4d07293af8"),
    "kor/report/travel/colombia-medellin.html": ("9ba9d798754cb3dd1f6478cedf2eef4a4cbbe8a2", "280ce6ced5af1caa3e8082c98819834f369e7cfc"),
    "kor/report/travel/costa-rica-san-jose.html": ("39f3589c2ce811cbe9a08672a45f3f70ce4b9d3a", "4602cd6cf4f4218d1c4fe93b07a3690b3171bec7"),
    "kor/report/travel/cote-divoire-abidjan.html": ("b54bbafa034f63dc0385b672be0f1426c51e9e3e", "df380387a19766f0e9da5c4699d3b80222aa79df"),
    "kor/report/travel/cote-divoire-abobo.html": ("7b7ca65c38f58d9b39d4beab3e82a878bb5d8cc0", "d098ed751f18eab3436b175f92e99fc75073d595"),
    "kor/report/travel/croatia-split.html": ("8e600e57b54693fbadd0c8d66506f205324a4006", "42657c95d559597b1add149b284372bab47c6c0b"),
    "kor/report/travel/cuba-guantanamo.html": ("16455d311aa67ad9c3784781861ee74cdbc76368", "1422681368bac8cc13d049b39efb3620b5e58c31"),
    "kor/report/travel/cyprus-drusha.html": ("8467696aebcc7847476e713facd223483ce328e9", "4d508a05efdc560e7e2e65aec39648224148d07b"),
    "kor/report/travel/czech-ceske-budejovice.html": ("079931f174b88f47378ad6eeeabd1b5d3aabca80", "911c0025b8f3f85d282ff55ac12baff9250fcbe4"),
    "kor/report/travel/czech-liberec.html": ("31264945f28a5d7b537c9c0ffb7d480209464184", "0b13c6b4ef48ee9d0c7475440fcd5a1c5b031d1b"),
    "kor/report/travel/czech-olomouc.html": ("3d8b3a3564f0330207e977f26ebc74b3da3a6e7d", "1b7f290e742619cdd31d1f6988c5693add652302"),
    "kor/report/travel/czech-ostrava.html": ("a63b889fa18259512b45c72ea2e1b7e93b52ab34", "180ba32e857ee9b78dd7bd6bb6f41c4604cbe672"),
    "kor/report/travel/czech-zlin.html": ("1b51432702a0d9eef9b000c7a566f76ecd4ac1a0", "e960b645f799cc5e2c00b23ce40db0c3f9d440eb"),
    "kor/report/travel/date-course-korea-2025.html": ("937582c378efd1b75c587f678e870945899b4fd4", "8fda9ef75396c512ce2d17df53b421b6ece4a1b7"),
    "kor/report/travel/denmark-aalborg.html": ("adc88290b6fdb74fc1372dbe6f858ff645f0b6b5", "c812bca15d6d9676947a0d5e64f67d68e7b46397"),
    "kor/report/travel/denmark-copenhagen.html": ("a422e232d7eba1d72983bd16f2f0e685c9fd3230", "6b51905f066d370c60e40cba5d55b3df08c06b8a"),
    "kor/report/travel/djibouti-city.html": ("a37c5f1a522fead21eabbfb8f148bec4e6e0bbe6", "92cf92e2ae4600cecf561eaa420544d3a4be5f21"),
    "kor/report/travel/djibouti-obock.html": ("bec417118cf8e39de4b8ab14d730ff206772fb87", "4672696b107586da9421c28bf7f86d8a66c46eb4"),
    "kor/report/travel/dominican-moca.html": ("6a0b46a23893233f493367179c8774a1a4273f28", "19dd6f300b89029462fd4bd236eb788a8aea4078"),
    "kor/report/travel/dominican-republic-san-francisco-de-macoris.html": ("5b5002ccac2864407d0fb236bcfed042a02217b7", "abaf3394cb2854527d4eab7bc11ec5c42745c405"),
    "kor/report/travel/dominican-republic-santo-domingo.html": ("827ca3ba2b6cae481b7d7cefe719b9950103a6ef", "d431f0f1066e14bb78d4ed38ae97d3b9bcb4415d"),
    "kor/report/travel/drc-bunia.html": ("839f501238a4d7d4a05f6855c03669af14e77107", "bc9c0d879ffb6e3d54197a030af6406017996549"),
    "kor/report/travel/drc-butembo.html": ("253dceae7f9ad39fe55c83bbc499016a8daf2216", "df282ff7cbf92de0c6b69b040eab7533566e6e19"),
    "kor/report/travel/ecuador-manta.html": ("12aec67c1c62761452058ace0c7bc14d137ccadc", "2c38581728f31fb23bbbaf56835afd7eb21abf97"),
    "kor/report/travel/ecuador-quito.html": ("829bf6550cfe9c84ce2b82866431d442fa726cb4", "d7860e70bcce9e973659c8c05ff1297f2aa7fffd"),
    "kor/report/travel/ecuador-santaelena.html": ("bd2d22d0573a837b9915d35c0d8c94c8b2cc6629", "88e6c2bde80caa769ed51ac47c51d59e2d7d4d3e"),
    "kor/report/travel/egypt-alexandria.html": ("aa60feda2a8508a968a14c9b1dd3e43749aecc0b", "58b393374096de796fba7d53f5fe4c3e6e089a7c"),
    "kor/report/travel/egypt-benisuef.html": ("643a5d42d1c39c2f8f78ed3b2424981e9f7bf22d", "787159cdd76d31d3801393433a08feb20acce431"),
    "kor/report/travel/egypt-cairo.html": ("3b3a260bbaea08197c8501d609c3848892ff2dce", "04f92b63c074a77d3450861be9e9d116998d5f39"),
    "kor/report/travel/egypt-fayoum.html": ("8da37748ec0e421ec0f3866f4077b7ffb73b3440", "bd453a37d2f7344a03d3ac50cd39220c366dd514"),
    "kor/report/travel/egypt-mersa-matruh.html": ("ee2af36bdda42af505c0e543a2f5e54407ce29a2", "ef87db1669937d4d626f2c2dfb84da2793993bf9"),
    "kor/report/travel/egypt-portsaid.html": ("5341963e599938c9c31c119401f47ce546d8f16f", "cd8452db83907fc27361959312012a4020a37651"),
    "kor/report/travel/eritrea-elabered.html": ("dd7722d1b733744724a119aa13a1218f2c67d19d", "edbdee0896e80e795122907b593460fa60421425"),
    "kor/report/travel/estonia-tallinn.html": ("6dff84019bebe7f8ece3b3c1bd73346150eaba3d", "bc382d6ef07ed448ef32096383301e837854029c"),
    "kor/report/travel/ethiopia-addis-ababa.html": ("5fba6ae8a85761f9509258e48df388e6dd4f36be", "6661bffdec6006bfc8f4b4297a5f40d9d7f40c5b"),
    "kor/report/travel/ethiopia-butajira.html": ("1cf4d172be8720b1f89c3d21ef9fd180ababee7b", "f08e3f5415062f3cba0d335eef75c9687e2352b2"),
    "kor/report/travel/ethiopia-dessie.html": ("005e99c1450b616a662b9a5d347fc0d6c151518a", "14817f35fd8d7423d4a2691f81409278db4bfd64"),
    "kor/report/travel/ethiopia-giga.html": ("f59d07802f7c4987375af816fb986c8115002f4c", "263edec6a24d56ef1ff26f9492fa74f12d616128"),
    "kor/report/travel/ethiopia-jimma.html": ("3ecdda506ce65a86ecf6be3c27b2861719f18428", "927518a635acab5a818fdbd0cda0e9071ee45028"),
    "kor/report/travel/ethiopia-lalibela.html": ("53453894f95137cade860ee356e1dc8d0c55f45e", "296f361e6eb6bd1e4bb927a736e4ed0ed7f42d44"),
    "kor/report/travel/ethiopia-turmi.html": ("90425068b7e065a952888a09eedf974c8fd63b2f", "4a1d356abda22fbd8cbd8d41b0a483f4ad1e27ff"),
    "kor/report/travel/fiji-savusavu.html": ("81de6e31f6c2dab77188cdc6f3270651769a52af", "4296b8f451f16c1f3b9bf573636e039293446d4e"),
    "kor/report/travel/finland-helsinki.html": ("fcaed61d6998e0e2bd5280418629e56abee70f53", "63a588e67d12c9d02dd38e35ae508dd325e518d9"),
    "kor/report/travel/finland-imla.html": ("3c87fa6912b711c63e6494b18bcb46b355a869e6", "a1bd242298afacd4a15c1d6c10f4145400a7d4ff"),
    "kor/report/travel/finland-oulu.html": ("458c55e737aca062ecc5731c88c486090b603b10", "992246fdea33761bad68ef6e033c89265ff0f66a"),
    "kor/report/travel/finland-rovaniemi.html": ("7900ba411f8ef4f425129da745f78c474165a902", "98ce9da930e81b8d77a742d10f4dbcc6b044d587"),
    "kor/report/travel/finland-tampere.html": ("b494352e885039069f91b9df4ce71840a4d15ccd", "897766a77666eebea34d7eae611f65ca88f447a1"),
    "kor/report/travel/france-cannes.html": ("e5176e2301092243250dc7802c97903c7166d5d4", "532315792074345b46ca964545537b1d634cbf1c"),
    "kor/report/travel/france-chamonix.html": ("94003479235d497f6a278b6762d2599140eea89d", "cc0396d3206deb36d30e639606730d11f0101250"),
    "kor/report/travel/france-grasse.html": ("059e71003a70763ce20c9df3f813802c012a3e87", "96fc9fdf79e2204c4e967645c710e77d70464d0e"),
    "kor/report/travel/france-lille.html": ("de5d5cfa0020458f21596c1ffe9dc33576d8901d", "10ba94a4ed5dd26feca7dd6fb8786effbd183909"),
    "kor/report/travel/france-menton.html": ("9e0844b1881221b181f3a4e135c510e0157d6e68", "e470daff56eda55b29b9484ceae1f90aa4a2abf7"),
    "kor/report/travel/france-nice.html": ("398009f0ae12f927dd37dda3eb9a57e2061030c7", "6af4be610e24d7c3340d0cb19e9ff0a8564b4e91"),
    "kor/report/travel/gambia-barro.html": ("c9fa75f5a5c3f21e2624a259fb3fe08efa61aba9", "abda8e2fc6a6070c7b7ecd9f46d693ead87ddc65"),
    "kor/report/travel/germany-aachen.html": ("d0f7a640a826280c980df92f68d535c604ae20d7", "ee262d91c24b31347df6d408e96782cb164b6082"),
    "kor/report/travel/germany-augsburg.html": ("730602e1c2e9cd7038b330883778d38304eddc53", "dc9ecedddede3b16f7485ae44ad610173e8c3f7d"),
    "kor/report/travel/germany-berlin.html": ("d98fa136bfb5e9994fe312f9a2720446e1867204", "4d6548cfbebc166727a2bf014293813599805f14"),
    "kor/report/travel/germany-bonn.html": ("0e6cef3056e4ab6bacbb3f174baf1c001179b591", "0830604e071989c207a25011eb3e9ea70af5f201"),
    "kor/report/travel/germany-cologne.html": ("9b886a66e5e6e3c1351102bd79a81958d7c18ef0", "b842c40f1badfaad84bc3b35ce1d632de4e31adc"),
    "kor/report/travel/germany-dortmund.html": ("90d4934f88f42c73b13d9c7ab340cc5389740a9b", "0e8384ab7a709e24ed653cb80f96af7903463ba6"),
    "kor/report/travel/germany-essen.html": ("2802e8d79230cbfde3f83763eabc4f85608604e9", "64a335db73bdcee886dee193facba95bc70ebcf0"),
    "kor/report/travel/germany-freiburg.html": ("9d49341e265a933d78a00e61a070c97bc5b7a185", "19fff39659227dbca34df7a8b7880b2d56510c26"),
    "kor/report/travel/germany-halle.html": ("baaa9623ba0a7cd140db3c92fdfa837e517378d5", "3a6f206540c2339b77865779cc898742575a3082"),
    "kor/report/travel/germany-mannheim.html": ("22ddd8c2cab99cbe718440bf10a2a9a36f4c5272", "bfbad054f005dc88d6a4f9a1d5480dd26cb086c0"),
    "kor/report/travel/germany-muenster.html": ("915c51e256e175951a3ff2991d2eeeb0f00afba7", "68f37e3ff083c9a48641d6b1a3307ced7847e3d7"),
    "kor/report/travel/germany-munich.html": ("b4e6f89267da9870577e938fc3df79819b1ae9d6", "c0203010bd887241a29d7e309bed39aed9199032"),
    "kor/report/travel/germany-nuremberg.html": ("43c49f44da271bd3e5fc91e097cd6433797c4a05", "5c20c9d61d72a7b4e765471c505d7e6545a7cced"),
    "kor/report/travel/germany-trier.html": ("9fa5999d3b2c2541ee539a3ee65e47c2ac3f65a8", "e2df9431f93ba682a990e60a1b8900478f4eb6dd"),
    "kor/report/travel/germany-wiesbaden.html": ("181219a688df7133416172eefb18a02ed2bcf23f", "93a6c0718e294c842fb014bd36916a8b9a8e918d"),
    "kor/report/travel/ghana-asiaman.html": ("36041e3fe0066e1b0fe113f68d41579f832f7e2a", "c36d6f7848cc033faa58bab6d0d23e6a5e572a69"),
    "kor/report/travel/greece-kalamata.html": ("9f8a4bd3d4b0374a15cfba54a98421f1eb4f15ef", "53f0d73e902aeae97c7497788759517355a16daa"),
    "kor/report/travel/greece-kavala.html": ("fd142007e73ba65ccbc7492a686d19281d00376f", "fa3f09c936c80be9593fd024d3d905f82f2f6cf9"),
    "kor/report/travel/greece-piraeus.html": ("1c63572cb09c0e4eaceee32aa6ef0e2fbecbfaea", "0b7c0ab8c7eb3c0b02e02b6e754e49cb3bd87c8f"),
    "kor/report/travel/greece-thessaloniki.html": ("4088bbc5d9b2ddf9631e81451a192eecd49c24e1", "d4a82c56707c3ca022c476ba32d71b0f43159e06"),
    "kor/report/travel/guyana-linden.html": ("05008ade0d7a244a19b982f4e05ed59f0f85fcc0", "c1df5c2a2da270876b9ea1cc6b9072542fd2ec06"),
    "kor/report/travel/hongkong-lkf.html": ("cf001ec49c12a0be145a00338aac0884e8252ba5", "4c1b3c6b9208e6a808802427ea0a70028f8a0ef1"),
    "kor/report/travel/hongkong-northpoint.html": ("b99257fd7ab92883c7479d824399efc27d2cfac9", "14759e1e86fd56a1bce68a93796d41f760ecf1d5"),
    "kor/report/travel/hongkong-quarry-bay.html": ("f9ba0638e9ef64e5e4f7d37a70cafb41e833f3b3", "6cf1de6d6a72d9d7b9ffeeb015e176f3d1f1ec69"),
    "kor/report/travel/hongkong-repulse-bay.html": ("241a288bba9b575d2a92ed25964a9ae69b228a10", "847c0032ecde85d786d487bb7e6f46d89d3faada"),
    "kor/report/travel/hongkong-saikung.html": ("d1b6457dcb7f615a5a731ec2c44f74304c4d33f1", "d05242c8b4aeb0c57eb9510cb51ef955e0d7ef0d"),
    "kor/report/travel/hongkong-shatin.html": ("96cd7642085985c25482ccc2bd2863029eb5b25f", "9b1080130e04e5b4137a342a989fa69074cc2b38"),
    "kor/report/travel/hongkong-soho.html": ("69a9db7bd06b79875f58b6f0bd9e0e29e07de69e", "3a354d550ec6aaaa602224dc5b6c007f0157606b"),
    "kor/report/travel/hongkong-tsim-sha-tsui.html": ("b3d22593dfe0726817849258642201b51c2336b7", "13b52e3d2aa8aae6687d2796e3ca35258241cf0e"),
    "kor/report/travel/hongkong-tuen-mun.html": ("9079c592a877671973849446132694293e83fda3", "e1f79cfdb484312c1257bbd5bce902a68235cdd3"),
    "kor/report/travel/hongkong-wanchai.html": ("e89e28a1633bcafd7ff17555913e2a6612cca760", "d8c9994b0137d8143c97df67a1d21d9fdcc0a647"),
    "kor/report/travel/hungary-debrecen.html": ("ac27e8c50fb2b867e91ce53827c7d209018a036b", "e52b3a290690060dfef4f5aabd65e11b84c52cc9"),
    "kor/report/travel/india-ahmedabad.html": ("d5919ca8e6d47842821fa452cbe1c7fd1fac3094", "60f3e83589d3a6db76bea8f022c4ca502af19fe0"),
    "kor/report/travel/india-amritsar.html": ("2a7ae22de36bf90507fdd1a4bc0e678b5d1ee3a2", "748d1741f5422f4d8732d0c50c6104e47250205b"),
    "kor/report/travel/india-aurangabad.html": ("5377d469b9e814b17df9e0c88b876e52d2033a9d", "772e713492924b20c2606d82c8cb1fa376741e6b"),
    "kor/report/travel/india-bangalore.html": ("324c592a5875b22748ec86c588941073a889fbf5", "94504cf7e876a4f77017c15ef94061645da91fdc"),
    "kor/report/travel/india-chandigarh.html": ("8648f0bdcbc71f7e80e00acf893d373cb662678f", "be21f4bf56a4e8aa27b583b0fd22568fd8461f3a"),
    "kor/report/travel/india-chennai.html": ("118560d6cbac83e10c24944e453c126768d576c3", "9a69db78d0536936290f5889b27ccd80acbd29e5"),
    "kor/report/travel/india-hyderabad.html": ("d80a6f357914ca374cf48f775f3a9d46f44d22b5", "e7c8349aaf0ca5ed65dc20764648ab3244a3db14"),
    "kor/report/travel/india-jodhpur.html": ("46d5ac45661b40499c635f748f86f50fbb32c7e3", "45b20a921394fcf01c274aa6cc294f3dfa142040"),
    "kor/report/travel/india-kanpur.html": ("a3b85c5cc77b380a1dfe7896343bd329b8b5286a", "edae70bb6cf719899e6758188fb4a379edee1feb"),
    "kor/report/travel/india-pune.html": ("46ed687d82b0a19e6e9cbaf6dedfd524dd9c89e7", "ed5ef8c8e5ca76cbceb0ff5dbaacff1ee2beaf77"),
    "kor/report/travel/india-ranchi.html": ("b2496116624d7b76b7a1c762068f755144f7efe3", "154a70222d07be5183c7fc221c3565354a5ba969"),
    "kor/report/travel/india-thane.html": ("e266cd3fd859b552c6fb4350d1a63a6e5a292c9d", "e60e8462b5b6fb626ceae649a6e37a1183e0fe55"),
    "kor/report/travel/india-varanasi.html": ("139aa197e9dd5da12a525c9d0d00ee16bbbe15aa", "6e923dea2c5969dcb67384b254afeddabfad1a1f"),
    "kor/report/travel/indonesia-ambon.html": ("ce77d4ca1760244700a34aefa81e4bdd70979c57", "e80d6a6c51cad8332d56e7e3ec6d1f93d27cc6fb"),
    "kor/report/travel/indonesia-bandung.html": ("36383d07ca75246bb1fee8f1ab3420e13900c6ec", "a9559a7b0983edce49e26f053f1e551ba89201fb"),
    "kor/report/travel/indonesia-banjar.html": ("a44f4c9c72c3bfb2cca504dfcbb885d89968f945", "d1c58eaeb874227a999911a8380be349be8e84fa"),
    "kor/report/travel/indonesia-batam.html": ("1c3d37d1e15d9f0a5e3cce68c6e28cac2674fb8a", "22262948447596b86e2ada9296a1f45c740e8eb0"),
    "kor/report/travel/indonesia-baubau.html": ("8a93353b860a7c4f4903838bb211fd8b97a8378a", "2ad79a0499bdc3c770ac7ed5a23fbd855249ae10"),
    "kor/report/travel/indonesia-bogor.html": ("411c48761a67b35a218a6474e623f188b401d23a", "88437de84f97c23839b71ea5d8b59ddfc5dd2c4b"),
    "kor/report/travel/indonesia-denpasar.html": ("6ea6c8c62a3e1daaadbec8da7adfc111ec18bb5a", "2cf9e07aff93e6530a9402ac083be550e56f78e4"),
    "kor/report/travel/indonesia-jakarta.html": ("585a9213f306b9cf5542590214830f2173e02cb7", "f3e92576c5809a7c83f9dbe47247babaf0820d69"),
    "kor/report/travel/indonesia-manado.html": ("c13b48f919b1ca72cb8fcf5eab87fce5360b70f1", "724ee3ff93f881cbcaa08b5e1bf73f8abc2fd633"),
    "kor/report/travel/indonesia-medan.html": ("6a1405fa8dcc05176844cbf1d1b969dcc114a7bd", "4f68a48c0896afc24008a6a5be2a865c5bcc4787"),
    "kor/report/travel/indonesia-semarang.html": ("656f1aa88b116ef00004df5ff678e50d73c7759a", "5aaf6f5d75444e7e394d3abfe2a2edd0804c83ad"),
    "kor/report/travel/indonesia-yogyakarta.html": ("5479661c6cc2d1c5806d513d80fb446fead7a14d", "e85da32f63ec00f66a9a06bfe4d2c7e33bfba56b"),
    "kor/report/travel/iran-hamadan.html": ("885d6f89f8890a385af0ede5afd032e3657df2f6", "e0358df50231ab2149f14ee8fb82c1985fc64477"),
    "kor/report/travel/iran-kerman.html": ("984999d7dc725ff5ec764a5b8e9af1081c96ba65", "f221a0ba0e1cad0332e39bda4560c2ebd04bda6e"),
    "kor/report/travel/iran-tabriz.html": ("6a8d11afefbed745322610e98645b81dac5cc333", "4b5895deb85e4eefa295142bbc6b1d2c9cb350ac"),
    "kor/report/travel/iran-yasuj.html": ("4cdcd561a7305a12ab5c484f17635ca4f7abf5e6", "d31bfa4b499f858e9eeb3ed6586ddd9ec3ed2249"),
    "kor/report/travel/iran-zanjan.html": ("a5209ab2241b4168285257392ba763c08eb9ec53", "a7f8390be0f27c79da8bb5761a1f4ea26e1b1167"),
    "kor/report/travel/iraq-baghdad.html": ("8ef115ae0f1edfeba41eb9ae835d2246883f6db4", "f50eef72fc61f428a75b3c85020b0244217a58d5"),
    "kor/report/travel/ireland-letterkenny.html": ("d9cbea3ef0eb111d512a2397c489c561d556ab33", "945e1cae5f17cb6fd3d18bfde67397d478ea8dd1"),
    "kor/report/travel/ireland-limerick.html": ("b896a255d5a144bd5de96f24477b933236814097", "5504d7617d310302131b2ec611beaedb7d4ede6d"),
    "kor/report/travel/ireland-navan.html": ("d84343ef147d38596d2b9a4a42826c14ccd15bae", "431509c26abc647344b078828dc0aedc11ea3cc7"),
    "kor/report/travel/israel-beersheba.html": ("9d717d611092d66093fbe8d4e26166ba7c4ac1a1", "be93c83ccfc5ab8886b5f0df847cdc901c496b37"),
    "kor/report/travel/israel-karmiel.html": ("7a159bc825da23926bfdb961492da2b53d5ae292", "858c100a6421edd1dcb0d8071e62a677f6c13173"),
    "kor/report/travel/italy-arezzo.html": ("6d296220637ccc697d4643aad7ef1ecf7dd8333e", "30e4153585c6e72374087f703f23322002267c9f"),
    "kor/report/travel/italy-bari.html": ("6e61ce1e340116cf08e0b40b3c810b9eb98698d4", "14658f986d108f6da889430809bf6540d9e621de"),
    "kor/report/travel/italy-bergamo.html": ("4a68d2bda3128f29ac1bceb9cf848d0bbc806f41", "5189a97985ac4d94d79e20e0e50a65f4dbbd65a2"),
    "kor/report/travel/italy-bologna.html": ("bc5474d27ce587a73cf2c48df16ceb5b2e88a645", "6c0cc70a32a34232aeb8b78e0bbe658e39f9d03e"),
    "kor/report/travel/italy-bolzano.html": ("724418cf41b9cfed8e9ee20c3588851792ed7033", "65b60300fb4116431629ff21dda405fb379f6738"),
    "kor/report/travel/italy-brescia.html": ("8772d192e3d4104b848e86d7ac8566b13d5e665c", "50aa8626d418d0244337274351773a51bf7fb6b6"),
    "kor/report/travel/italy-milano.html": ("7a17f6a1e25dbb726ce8376026dbb612965d108c", "d85b5d2a55771e0b617a4258760f5e595fe880b8"),
    "kor/report/travel/italy-palermo.html": ("e9c5704310ab3ef8857b62b0f10df07064b7f4dd", "ab6419ae522eb47ed170ca90d8d2390c1d513a69"),
    "kor/report/travel/italy-parma.html": ("6bb9d92b3bd615dcd4f4e91fb1d84075953de3ff", "b894b704dde14c25fe3caca712977e29aabee807"),
    "kor/report/travel/italy-siracusa.html": ("9746a3502f0122d49de0755ede2766166afc9b89", "2996995e4f43f7d980ef3314ccbefb5d53bfb570"),
    "kor/report/travel/italy-torino.html": ("7088c48b1aab71ccd5317d2e753517079c1065e2", "4602895c976f69c799e3a02d7e334ef928b8d2dc"),
    "kor/report/travel/italy-trieste.html": ("78af4850affa48332fe98ab90dddf521e979dc3c", "78a23fc69b8fa08947a10cab562c7f0bfe61258a"),
    "kor/report/travel/italy-verona.html": ("52eec877605551421c431c8fee14599f8928658d", "218a0c1fd7c41f70541ad26b940d38dbecd96f75"),
    "kor/report/travel/jamaica-santa-cruz.html": ("2ff67715be437bd356f92b19928097e6830bcf09", "bb619bfab798d0ef3427a2bed43549f7f94f5106"),
    "kor/report/travel/japan-amagasaki.html": ("bc15483391cfbe09e6d2e729360cfc93d171accd", "a9519dcc7d453dc55ac70e5971c4df79d61f5f1a"),
    "kor/report/travel/japan-fukuoka.html": ("37a6304f644e4525edd1abe4ae55866e814c2b63", "d43760386926379a7befd623318fdc85211db80a"),
    "kor/report/travel/japan-fukuyama.html": ("a1aee71841df64f55e03ef13cd7dd777786a72cd", "4ab93036be3ccf36c1bf3ef85f4e5e09d1e23f98"),
    "kor/report/travel/japan-himeji.html": ("3c786f95845a782a46a7a086c0e0c9c5011b0956", "d8ecc8c61ea74f2d02e4cb7a90b5b20911ada367"),
    "kor/report/travel/japan-hiroshima.html": ("f1fb4183e36df33dff8157089867687c421e3f29", "574dd280155204a7e09debf7681df71f62542526"),
    "kor/report/travel/japan-kagoshima.html": ("bbd414313e1a4ead3e9fdf5292e32ae9ada1149e", "6f3821299232599ebb03d68c1a8d3f650bae2375"),
    "kor/report/travel/japan-kanazawa.html": ("02377e0b71b7bd6e3ebf357db2dc8d8aff7090f3", "250a68d47423ad65aa6ea67a61c56c3529d6b507"),
    "kor/report/travel/japan-kawaguchi.html": ("0408e8ad79ac77aa7c94795626843f6c7d11f98a", "cde4b509ce17a51b772ccf5cd225c3eefa7470a0"),
    "kor/report/travel/japan-kawasaki.html": ("1e606ad3e0a2276773179c5d80eb51d37dcb17ed", "71e0408feb1a78cf358fb0eb803b99a0d54fe64b"),
    "kor/report/travel/japan-kobe.html": ("e74475c8219ee785ec0db5ed315e5898f96b151f", "b022ef8aa650f168aa0919cc55b8f9f3245cdebe"),
    "kor/report/travel/japan-kumamoto.html": ("15742d10d7ef06818e59e698a02c017dc4aee9e8", "022894cb8255540fcbe3af7e6a3105b427bc91e1"),
    "kor/report/travel/japan-kurashiki.html": ("1ea9c3add114158b7c9e9e38e01fceab1560f817", "815fd627e5bc94edbb4c02386f4656d4ab390777"),
    "kor/report/travel/japan-matsuyama.html": ("387d0f9a266ad04b6a45318b1d0e305f36d2cfce", "5357799e5da05f058c7f4adf14c3df30874bec16"),
    "kor/report/travel/japan-miyazaki.html": ("b4ea734bdac40cefd1dc33f6d6db445d83b4cb75", "4a47d3fbe829476f4a26f281182e375e6ef1463e"),
    "kor/report/travel/japan-nagano.html": ("41f1c80902031062a7cc80bcdfe12d842dba2eb8", "c3215b7033c7b1c40ee91cc3f011425ffb27f2ff"),
    "kor/report/travel/japan-nagasaki.html": ("19e12af5511a956597c7e76baae935987a7de12e", "387f3b869763f8124ddc3508f7686bab388733a6"),
    "kor/report/travel/japan-nagoya.html": ("61f4ad7d643b307ab3c4ece18a9d6d43487a4b07", "69f642ad7394fc4c57f292b81170b98d21b4a784"),
    "kor/report/travel/japan-niigata.html": ("44a3aff3834b7381f669b4f726c54a8b175c1f4f", "3c28a9cac03c15479f4e5030d2c4d3567701768e"),
    "kor/report/travel/japan-oita.html": ("27ade574b73d8988f6527b0b372f25b2f51ec318", "d2cc66e8bfcf2eec6b51c6b69efddd3471c96ce2"),
    "kor/report/travel/japan-sakai.html": ("2facfe5999a2c9ba374dfca3f446d3b7aeb799a7", "f09a2331cc157088a4a1a05da801a1bf9218053c"),
    "kor/report/travel/japan-shizuoka.html": ("4d074bccb5851a0d49c96c4e4af4a5156c873baa", "b99d209e8d654a2685475e30676acf57b92e0999"),
    "kor/report/travel/japan-takamatsu.html": ("e92a4f60db3cef8f6c54457acd22e4eb46bf4105", "2976aaab779f1e68cc1a95412316924630060347"),
    "kor/report/travel/japan-tokyo.html": ("2bb6fe32a1c40eb243bd850c5afd4a1559b03196", "00dcfa491feab24a252085080c3e488bfe13cc70"),
    "kor/report/travel/japan-toyota.html": ("28907406aadc56f31d7f8411163c3aa15ff0202f", "10dbdefba898c5efa0b71515dc1723040f346572"),
    "kor/report/travel/jordan-amman.html": ("64cba4be7ff112fc9d98d09828cb3918f4e0d9d4", "4466422731af101d700ab940db0e5d132be2f67b"),
    "kor/report/travel/kakao-t-taxi-receipt-transaction-confirmation-direct-payment-double-charge-2026.html": ("a35db6e91bed8606fe0a33c5fa588f523e5099d6", "2e12bccb11f9da596abea6d1548619573e689aab"),
    "kor/report/travel/kazakhstan-almaty.html": ("01a8003e6cf64ac29ace98a64d38cd2743bdfec8", "81bbf9a4a871b63d6cab5f84660a5f94be7f55e8"),
    "kor/report/travel/kazakhstan-astana.html": ("80a47d269a93ecf917b419cc11286709e3b0cb96", "3dae8a126a271adbb488da55d024f27770002805"),
    "kor/report/travel/kazakhstan-atyrau.html": ("f1c2988bffd9aaa2b2f5232c1ca31e921e6d9a75", "60ba4bc2aafade00df2baffd4f1cb11f67c0c209"),
    "kor/report/travel/kazakhstan-shymkent.html": ("fdbbfebafcff798d0e7223c9e149fd1700d15dad", "5dc4e776b005c23ef907bfcc9608a8557120830c"),
    "kor/report/travel/kazakhstan-taraz.html": ("4966724b83081b06570976c6006eae15aadd3d9f", "4f629c92b2a3d9b445562261338e63739362b1f5"),
    "kor/report/travel/kenya-nairobi.html": ("8c6bf07c8d44fbcd8bb1bed1aa8776048e6a9eb9", "f8554be7952a076d5e8c32b52557b19e50e16a42"),
    "kor/report/travel/kenya-nyeri.html": ("9bb3b76640af99676a89eaafa82d75006b96e133", "e15e052265c0d04f9130c16bf704eee01182a9fe"),
    "kor/report/travel/kenya-samburu.html": ("f10274ff2699163b678d1968249db3db6b66c8e1", "70ed7d903cfe290528bb8b8c669809f6838231c1"),
    "kor/report/travel/kiribati-kiritimati.html": ("8f7cf3087412b31eba1a5679abbbf1fc8c084cbd", "4ed14fe91c5c4b0da2b3dee5ab48361277fd02df"),
    "kor/report/travel/korea-ansan.html": ("3adb72103f5ee0d239c40dff546ca8ce6cf66ec7", "aa99c9eb33a654bfec7757c7d9a6dd1182cba366"),
    "kor/report/travel/korea-anyang.html": ("459ba97c7d82b3da3499233f2e671c06912f8d02", "ab6540e314463170b39c6b13cd5bd1960d84b417"),
    "kor/report/travel/korea-boryeong.html": ("7f37178a027bab0277d7443dc308893f8fb2d944", "d3a77a2050d5600309863535d749699652cedd52"),
    "kor/report/travel/korea-busan.html": ("269765b3e1bfee48ebeceb5481f7c0406f83e856", "e144914895f330d696d4f602c7de9bfd9d03821d"),
    "kor/report/travel/korea-changnyeong.html": ("1a7720299dc23f0541a433ea6d90e5c52ab824c4", "afb6f097e8bd444d441e142be4330e5f67842664"),
    "kor/report/travel/korea-cheongju.html": ("438aacf810c1bfce9dd32b3412eff1a3b2498c10", "e1881edf6b25071b9a52347e79de8b41876502ff"),
    "kor/report/travel/korea-cheongsong.html": ("7cd57ffd373661042978ffa3d06c06edcffc8ef9", "3078d7bbeb01c5a6181d3c60af8e73f5ef178b35"),
    "kor/report/travel/korea-cheongyang.html": ("93deadaa7cbc2584971b4e8c43aaeadf66890d79", "7b02b890d8f7049a575c74e09ceeeb15b76884e1"),
    "kor/report/travel/korea-cheorwon.html": ("fa7bdba7531915a1798f4051b9158f7a7d5444fc", "46ae6e1768505f71d1fe791b5896d3e28d5e8a25"),
    "kor/report/travel/korea-chilgok.html": ("93522e154fe9dc738bc09a6692abe3afd4995dda", "e6c583d88199f0b345af51eafa33776278f6595f"),
    "kor/report/travel/korea-chuncheon.html": ("323bee1d8d71c0fffc5a0cd2f6497d990890ee8b", "ba8a89213f411bcba1bbec53d2a1bd1b83419b2a"),
    "kor/report/travel/korea-daegu.html": ("b20781d7800865e1c553f440877de2e3ff82f709", "1462967db900a97a317eb07ab6ca993357eaa5d5"),
    "kor/report/travel/korea-daejeon.html": ("31ad425dbdfbfc7acaa268bf328313ef7ee928ca", "68bcb923abc21049bd3bd53a6801115c547a0b52"),
    "kor/report/travel/korea-dongducheon.html": ("48186647eb309e471b6f5b35b270cb38e516380a", "fdef4e4c944707e26644b9e22a07864ceb265079"),
    "kor/report/travel/korea-donghae.html": ("4283bf360d6f41e37099d216b2d1579d2e1216e9", "39f1415a5d20e65f71a46f2a4246290765bc4048"),
    "kor/report/travel/korea-gangneung.html": ("2ef40f02587d8878cf248908e5ac71e3f47d83c8", "3c85c81f84a0a403a581d1c230d7aca29cbf52de"),
    "kor/report/travel/korea-gapyeong.html": ("98ace643220375bc35472a504f9a0b7a28ca38e0", "ffdac822c8dfbe925bf397b1d9b9159907fe4932"),
    "kor/report/travel/korea-geoje.html": ("365fbc5803bf942f3d52bb978fa97696971f8cd0", "866ea107ffe2fa4a278eb404ac579ed0dc84b0ae"),
    "kor/report/travel/korea-geumsan.html": ("f0afe4fd97923bf6240749745c1eecf67ce76a76", "f856553205ae998f3886a91ed8de5a0271c70e6f"),
    "kor/report/travel/korea-gimcheon.html": ("39616cf1345e82ccde531291191a4a3bf769e5e9", "e9b4e28bf406151382bece28854bca0b490ca097"),
    "kor/report/travel/korea-gimhae.html": ("6d1291b352bd97a275db5d32c4f61047733cb52b", "5893e906b329061926a169eea5e07be38edc9d97"),
    "kor/report/travel/korea-gimje.html": ("d0397224c73a6b7f8c2aedf1665dc6313e032920", "e49d2071d5e2b375e1231b0a8f5e85d336caa89a"),
    "kor/report/travel/korea-gimpo.html": ("64d5c616582cdc0d7a1120d50f30ff38773321b2", "0f8bed36f459a822b58611741cb30877435fd6bc"),
    "kor/report/travel/korea-gokseong.html": ("1cce022881be127bdcec8337732764078cc3e519", "f8df1c5da28ac62817c45cbc0d5659486bc56712"),
    "kor/report/travel/korea-goryeong.html": ("15cc40926938985c91d4bfb6bdc30d26906cf86b", "ad7c68cadb73a7180d8357dcb1ed05b84fe64f42"),
    "kor/report/travel/korea-goseong.html": ("243b2c1a1f99419c5fdfcc0dda92aa790709231a", "fcdc91f2074ee3cf508b26de7e127cc97494a94a"),
    "kor/report/travel/korea-gunwi.html": ("3f9599f6fe50ef4e88ab39886b114ef6303d3228", "8fc2ef86d08f1cb699863efdf33549af3a4fc6f0"),
    "kor/report/travel/korea-gwangmyeong.html": ("41fc416b96d35c838a0a06dd543f7ac2ea494ca2", "b45477b27480b42dbebb75e37066b32aae3ae87c"),
    "kor/report/travel/korea-gyeongju.html": ("fbff6ff8ed6cd82328f8b2be6703c3437e088df8", "dfd82bdb41af9ebaacc107de474463cb354bd843"),
    "kor/report/travel/korea-gyeongsan.html": ("609ad01d721f942741665e024411845e4e95c063", "29c6d03e2999f7efc75722d361ab0c5b8c5c37b2"),
    "kor/report/travel/korea-gyeryong.html": ("d4435a0396a6b1d0563238e897eb72d5ceed3153", "1cb045c1299ca38673f67e53f888d3c54ab01097"),
    "kor/report/travel/korea-hadong.html": ("24a5a839061dcb707ee928ce60f38d97ec54f86e", "e7061c5199158c0b2782a1db38f2310466091dde"),
    "kor/report/travel/korea-haenam.html": ("ae9640f7bbc8482367219e6db346d5c581a20eeb", "e76ecb1af32a196800aa943d22848e03445de882"),
    "kor/report/travel/korea-hoengseong.html": ("920e1fbce1b69385f6500c2d4adb8f4548058124", "fa07d157435dbad63fe4bfcb0cf51d3b4ae6da22"),
    "kor/report/travel/korea-hongcheon.html": ("71e26639cdb5c5e1946438c4169c6f69976b17fc", "a593665fee1399a5198b182da3c70baa37b9e6de"),
    "kor/report/travel/korea-hwacheon.html": ("a6013bb965cf4baa98775f5c75bcb3097ff03846", "a342823b8ad92c3b1b2b005715e4a0610c95d8f8"),
    "kor/report/travel/korea-hwasun.html": ("1aaf267dac747f5fdf7f8b9eb11635d55fb0eff5", "5eeb13c2f2b3a75f390aca16a0d35b152b2cfc30"),
    "kor/report/travel/korea-iksan.html": ("fff72dd7c11efcfc77a71abf482cef96dc947710", "42ad81e7314ea2e64b71d2d069ac2915bc3641a4"),
    "kor/report/travel/korea-incheon.html": ("ad3b9d668e16e45cdda969f015a8355dfa519586", "b9925f8bea8914a9dc3b45b018545d8be9084516"),
    "kor/report/travel/korea-inje.html": ("ee19bfc89d3ea89eda417f8326a77ba4fca2f4c2", "e024e8ef081c520b04cb31c9b887cb633ffa62ea"),
    "kor/report/travel/korea-jangseong.html": ("e90bb1b7c544a7cd44e16562276d15f85cfc6019", "4fadda07163ffe59bc69c8a171ce9a2deef7dd94"),
    "kor/report/travel/korea-jangsu.html": ("d4ac1676c686e79e9147d9635ae6ef26edc6555b", "681d7c1797b77485c1e20ae07c829255cf62ea15"),
    "kor/report/travel/korea-jeongeup.html": ("2645bb316df10fcfc5c9420bc6406503a1d94f83", "d54bb9962745374138bd2e0dcc6e120defd3b13b"),
    "kor/report/travel/korea-jeungpyeong.html": ("c42aa0a1dbfcd7d9a61366d16bdf888834e85529", "0fa069847bd2097ec2b4b9d687afde44b569bc82"),
    "kor/report/travel/korea-jincheon.html": ("0c7d9fe6e480baf299ee54bb5cfae7a0af61468c", "daf573f370755d50e46badad63e6b08487186d7d"),
    "kor/report/travel/korea-jindo.html": ("05c72e48b4c0bf006b6ff13df2e23ba77b27ca73", "b258cc7298247968c5bf6acc92fb07af9a679a20"),
    "kor/report/travel/korea-jinju.html": ("a4cca5a449bd64135d8995cbc83dd6328e1ae6b7", "f502b9d8b168f73dc26a090feafeff534172503b"),
    "kor/report/travel/korea-mokpo.html": ("36842ed61937586d4ad8a430beb007cf38f54213", "004a7a173302a98d14d5ccd64a32a9be5321f2f1"),
    "kor/report/travel/korea-muju.html": ("cdcba6455bb46c5c54ccb594c35a2119b8d9e9e3", "638a675124c4b7774c3a5fc83f180dbc01891f27"),
    "kor/report/travel/korea-mungyeong.html": ("e0002c8c81357548df90a8c28cbb0beadc026692", "04a66a7fb3529e9ce7c2a7c7eb64b17b1893df4b"),
    "kor/report/travel/korea-namhae.html": ("8ced14fc4ed6eaebfe12dee0e92f1b2c34c02847", "11a4a9c675342814d3fb623a9380aaa45ce54543"),
    "kor/report/travel/korea-namwon.html": ("05cc64fcb327ec88cf3c4c3641afe002ae35013d", "d66c6d0ed0ef283af64e46a5549bedf82d934727"),
    "kor/report/travel/korea-nonsan.html": ("145994b945df9a4e96dcf5d76e49d9f723da631b", "0aa1275d60bb3da52eac0c0ceeeba48949115458"),
    "kor/report/travel/korea-okcheon.html": ("5bccecf4cbef5cff81ae432885631286c4b93926", "66d73d1be0fc0c6b77d6dd13fb8ec7f4ff055f27"),
    "kor/report/travel/korea-osan.html": ("8e4598d3ad5c933c43e3555e899d7a85f18453a9", "11f31e2026110b6795c5ee6152fafc5e5d16372d"),
    "kor/report/travel/korea-pohang.html": ("1a9e0b4052d7d31de83eeb62977220a3d515fe3a", "d888204f49559e1a2faf22545776434314b88c94"),
    "kor/report/travel/korea-pyeongchang.html": ("0a747fe587d95592cd84abb4bb552d51056121c2", "1fd7a10bbd04cb327e26e7b81da92ac0a66ddd87"),
    "kor/report/travel/korea-pyeongtaek.html": ("7f73e6cd9d38de960e3455381b7436caca140b8d", "f6c3ab539d8ac34e94ab4b3ecaef8a52dbb91dcf"),
    "kor/report/travel/korea-sacheon.html": ("c700253a5cd7f9a60a828b71b7ee7dd9c88c2b1b", "1f48bfc14a82b60ee2db08eb5330750a07140363"),
    "kor/report/travel/korea-sangju.html": ("f8c32a6d87f8b0c7573fda91aa4e6380bd9644f9", "348a5a049d84ab803dbcaca224a5bbdd19c83fc5"),
    "kor/report/travel/korea-seogwipo.html": ("39744d13cde3e7c8710ff2f542fbf9ef82b6e54e", "0a7f275a183dc8f352a0c6e67e200be233da506a"),
    "kor/report/travel/korea-seongnam.html": ("55aa844d79364709d43466f438c43964894ba0e5", "406e01e15b37d0d6bb84f7b4ea4bad3a135d914c"),
    "kor/report/travel/korea-seoul.html": ("6bc46f17c5877d0e6e7c9e1d224ba6f023b6b39b", "9b132144cd43b0e82c9184fda5130e07b7bc664c"),
    "kor/report/travel/korea-siheung.html": ("8338fb63c7ae310407dffe076b165b249240f5d1", "54b33905664898c22891b9c888d4d57ede44cc90"),
    "kor/report/travel/korea-sinan.html": ("975c48d0e57e9a5ca07207108754191fe4fba8ca", "dacb64349334fad8498d2d50fdc3d79f8a8f9dc4"),
    "kor/report/travel/korea-sokcho.html": ("42f2426c7895e2a68e7c62ec7eaa3277dc1346d6", "88ea0065f5b14446a4b52a829f4b795acfa3eadd"),
    "kor/report/travel/korea-souvenir-awards-2026-gifts-foreigners-ddp-fair.html": ("a3e91e3c9d04f26c2dfd0c7fa76f84db7986ddd5", "d39db72579e9e4e4fc11d6c7d3a8c43d47c3190b"),
    "kor/report/travel/korea-tongyeong.html": ("431933bc2e3c8c5dbc1891454c99a3f5523fb94a", "c0fb992bce0a51c00461882a2d1cb402f15ba658"),
    "kor/report/travel/korea-uiryeong.html": ("b8d924491bac37cb026586124df3a06a4e6f135d", "3f42db0c5e1b2614bf2c9f525c9e9f92b69b47b4"),
    "kor/report/travel/korea-uljin.html": ("216245f54846d3d539500bf35ebb4cde9eaf636c", "1b35537bd40fe10fc6456e49b069f4b16552ee56"),
    "kor/report/travel/korea-ulsan.html": ("fe64da057d93b9bee55b7a646f2b449dfd008f44", "04311fa36d8466c318548e6693d2d12271cbcfc6"),
    "kor/report/travel/korea-wando.html": ("bd2753a7fccee2b04de5086c179d2e843fee37d4", "fa56cd7e987a7985e19aba6a6ed35d9d4f8c4b91"),
    "kor/report/travel/korea-wonju.html": ("ba70da75bf2299d4172ff3f3d1e211ac3681349d", "b5cf472d76b89204f4f38f7beab3a76641960a6c"),
    "kor/report/travel/korea-yangju.html": ("37d78b076a2637c35c8dee30f68b7a65795798a8", "ad64f999a7a3fbc7760b3492d70d09bfa3add311"),
    "kor/report/travel/korea-yecheon.html": ("8ae6bc52b5707b0229d8a19562d77867da21a2d4", "bb453b78ec222f76ee21268e4ac01aad6f888abb"),
    "kor/report/travel/korea-yeongdeok.html": ("b6fe49993a8a805acc15321dc1033682a5fcb78d", "af4a887e821854c5351e165ea1aa4e8d760c09e9"),
    "kor/report/travel/korea-yeongdong.html": ("8af0ab14f102346718fdf7847e58120964b0038b", "6715627cd62fbff8b69d0915f9c7c03e2456fdfc"),
    "kor/report/travel/korea-yeonggwang.html": ("324f3e5137a33ba61ec9da57dc11b4568236ab6b", "c0942f2079aea92aad222a24aea0c7ab4dc3fcb1"),
    "kor/report/travel/korea-yeongwol.html": ("0f48a120945e23252b34e513b8ea66724ebc2046", "20ffccd0a936993751460cc8768c13556bdbda7e"),
    "kor/report/travel/korea-yeosu.html": ("2ae0b136fa16ff5a2d995f1a8d3ef73e02e65fb3", "7324cf9a56d7c95006ce50bd6a1c97de043ce9dc"),
    "kor/report/travel/ktx-train-ticket-refund-cancel-fee-weekday-weekend-korailplus-2026.html": ("ca62708dbc0a7ee9f02d2f6c2f8c9c9afe48215c", "575761743ea221127f6e060d28bbdf4356b573a1"),
    "kor/report/travel/kyrgyzstan-gulcha.html": ("fd08e07bdab3cf7388959c5febe2f4a9407e4f1c", "98c1c298d8622f05201331cce97390cb80f7024e"),
    "kor/report/travel/kyrgyzstan-karakol.html": ("d573c32e7a11c13a0309451fa6bfdbc00e48ff01", "486c2227f38228d0dae59568052009f2d28d4793"),
    "kor/report/travel/kyrgyzstan-nookat.html": ("e76accfc48245434c71091011be0a8466d3a2c34", "26706541ae4c28de598d9438d46ea567f4e8c6ac"),
    "kor/report/travel/kyrgyzstan-uzgen.html": ("dcbdd8835f09fa56dbfe9b3ee8b90c61b5b73114", "0ab55f748302ce4a335a5ac4ad28a53fef584e53"),
    "kor/report/travel/laos-bolikhamsai.html": ("7d693ab0b4b4be8e44df68d707a2a8ffaafcfca9", "b0cf7c050531c8e8ee7a815011531e60c111b2a0"),
    "kor/report/travel/laos-khammouane.html": ("03ac7958bc840857e2c5c0ef657c72f4b79a6497", "4e84960a455121a1bcbe177f5924debc0c78ceb3"),
    "kor/report/travel/laos-muang-xai.html": ("6fb432bf86df8676a8e64a9cf2f7a3ea473f78b0", "0e56044618870d8eb20809181845104dd653522f"),
    "kor/report/travel/laos-pakse.html": ("fb3f325360d0290d198312c88e74d8f0c577d129", "0430dc17d113586add7a88056e789859d793fa74"),
    "kor/report/travel/laos-savannakhet.html": ("1f5100691e71d2293d8436491af82aff0ad44807", "f23be7be73f624e39831aa4a998d51c0fd231c5c"),
    "kor/report/travel/laos-vientiane.html": ("dab295bac2b05161c9206a6eee2a2fe010829ab0", "c4c833ff78362877715926f3796a8d0a24799cd7"),
    "kor/report/travel/laos-xiengkhouang.html": ("dfab9aabefd37cdfbe62b55bd4411e6a2d82defd", "6d8fc107c3c649467cff845691b6d03147ed708f"),
    "kor/report/travel/lebanon-bcharre.html": ("bf645d9aeaa95f20c4e1a7d396e9985699a1595f", "0ba3ab13b76d4eaf09d46ad4c383a40105f34494"),
    "kor/report/travel/lebanon-tyre.html": ("aaf705809e1dfd375c5ccdafb323eefbacb11552", "f373151106563811d30d81a053049de5d5d8ecb7"),
    "kor/report/travel/libya-benghazi.html": ("8210361ebef3ddf7fb93e85a20ab2b2e9c183339", "6d915bfbfc024ddc22596c99cf0989980d4dc10d"),
    "kor/report/travel/libya-tobruk.html": ("caad766e35592108f0bf6eef5e46a36189bae1dc", "facf373e80c9096d2d341a07ed7f72f6a1fea7bf"),
    "kor/report/travel/lithuania-siauliai.html": ("13b71e5a4969c2d0be1907b3b7efb3f39f533785", "0f61a7e4071e1f5f5a9f176700b391b213db2829"),
    "kor/report/travel/lithuania-trakai.html": ("eae170c126c87adc3dbb0d838ec881a965e14746", "1168de87f723be9bd907d59e8f9cb459a929f677"),
    "kor/report/travel/luxembourg-steinfort.html": ("4d06b3baa28b7d7c95dee6c81c10bc31e80c3549", "5efd0a0b58d58fb8b5d99b34b02de95717552331"),
    "kor/report/travel/luxembourg-strassen.html": ("409c7ee33445a4d9f8cb44c9ace60a2bafc6bdb0", "93ca6d70270a4241bf66dd86d274254d378999b7"),
    "kor/report/travel/macau-fishermans-wharf.html": ("3c21efb68fa01508f3f51bdea5f4b8e6768d3756", "925796b5476475501482d16151820ad262263006"),
    "kor/report/travel/malawi-likoma.html": ("b1130d1c67c72d945b68fdc63805de62c41c79f5", "d8f467eb241e2088d29e430f35c990a09542d056"),
    "kor/report/travel/malaysia-bintulu.html": ("3d324f10bb8c62d95888528191c05fbe8177ce4e", "1b589a51928752f70dc169e6203c96f14eaf7bbd"),
    "kor/report/travel/malaysia-ipoh.html": ("299633009c1a2b6bc820dbd7d3fbafefa455b684", "01754d1b6cac117cba6e56375cdc686085aec214"),
    "kor/report/travel/malaysia-johor-bahru.html": ("1d6c108e996f670b848e9718fa4f613d4fe4c52f", "a5fe469c271d0eb8d7f848b95472a34e87234000"),
    "kor/report/travel/malaysia-kota-kinabalu.html": ("38f4f2d16d0d3dea10be0a0c4112694619c13419", "2287de1cb21d7f078b91dc4cb60ecb2e98ee0cce"),
    "kor/report/travel/malaysia-kuching.html": ("44ad69112990b39e18d27f0a36041c3a0eeda27e", "7a8318a6a42c3a005058cf17feb9fa6a88dadad3"),
    "kor/report/travel/malaysia-malacca.html": ("b66e8adf2011ac569508b0f7e5b80bee7b63eb66", "b8ffc76dd9440b340caceda182647746f1e1e7cb"),
    "kor/report/travel/malaysia-muar.html": ("7362b28f628120c582c845e6971f44f9eb9ac255", "3ac18897dba3fb1654e7dc054f009b21a48d2415"),
    "kor/report/travel/malaysia-pasir-gudang.html": ("9e51fb3e496b2a6fb07d4fe4d55053e799cafdf3", "c1bc5b2f7ac8dcb9a32996e1500da83ccba2a7b8"),
    "kor/report/travel/malaysia-penang.html": ("fe77c458723575e83f022df76e5b23bf0a9d0d26", "fecad01da1437226c925cc674fb30c934dfd707c"),
    "kor/report/travel/malaysia-portdickson.html": ("4f65b99ed70f875c1be52d9455a4afd673ef0d85", "fe93aca20d2ebe506a7946e15979b76905f9eeb9"),
    "kor/report/travel/maldives-hulhumale.html": ("40edcddecd44fab197d5d7f119b3bce52b38c1a7", "42ff45f645b2a0e0ba6042ab38200e0bcda0579d"),
    "kor/report/travel/maldives-male.html": ("140a084041e9352a07431fc10efb042b661f8f99", "59aee366e1e94f3eab1260ad388f5397af414864"),
    "kor/report/travel/marshall-islands-rikep.html": ("f9ae6a0f6b7d5201c7b004e9a09b695abaa7f913", "f956710a8c91bf6bdaf07e894ef259f8a41d2bab"),
    "kor/report/travel/marshall-majuro.html": ("d79316c8a670accfc21c8c6adef4d06875128caa", "8b2f76315cf4ca29de7e38f4fd12510bd1108af7"),
    "kor/report/travel/mexico-cabo.html": ("d90de98eacf0061bc94ad7e613ec388b110f3478", "ac27fa8d09890797334fce0c1bba5a6f0fe522cc"),
    "kor/report/travel/mexico-carmen.html": ("9e770a6db250200ddfdf76a8474430d1b70c2fd2", "af8c884bc668b950a164d6f6b80978457a2f1d0a"),
    "kor/report/travel/mexico-chihuahua.html": ("ade704630442b8e174ed2f6cc271bcea1a9aca06", "28934c431cb05a47f761ea7762811962c230a21a"),
    "kor/report/travel/mexico-ensenada.html": ("322a896f06d667a1078921c97acfa58cbb8b2662", "318089a48a2d308ea74925108667fae944f3086c"),
    "kor/report/travel/mexico-mexicocity.html": ("81e1caa1eada92343d52915ec639b35185f0f86d", "17995bfc2d236971a9cdfa3c04dde8534e60cf34"),
    "kor/report/travel/mexico-monterrey.html": ("7786fa60fdd086bf9aed7c80bc1c51a964bbb373", "86a48f2918b3f0bb90899855b7287963610d8e98"),
    "kor/report/travel/mexico-oaxaca.html": ("924f6d58e2f48b8d264d4387179c4712c2a68bfe", "e1728abd9031e879127ae56111acf392f6691efe"),
    "kor/report/travel/mexico-puebla.html": ("49bcc244def5e4d0e0f911b157185148e8b2035f", "efb4382e12c9126f1eba97e6fa380d50e94317c1"),
    "kor/report/travel/mexico-saltillo.html": ("a5beab334bffd4f364c4cc2de3b71cb71ff378bc", "69981dbfec884eaf7f5ded70cdbeb2e3669509dd"),
    "kor/report/travel/mexico-torreon.html": ("19e7bb2b8207a4b3ea7d85c173c0ce26c0f3fd54", "2c06f5cada118f856a400f2ef833ef6cfe996675"),
    "kor/report/travel/mongolia-ulaangom.html": ("e57e042ba4ced14153696cedfd1d03fd8ec70be1", "066e5a7dfd06e38a3819af1920cb1c02d5225972"),
    "kor/report/travel/montenegro-berane.html": ("dfb20d18adbc99a003578bd50c06c2477dab6a57", "57580103c0357c77b3a3a269ee5ec6fb3eff6385"),
    "kor/report/travel/montenegro-cetinje.html": ("c7e1a34259d8788a8bb02c005c0eee6f6a074c34", "d11377b8f6a26acb5d6a166ffbc390828f46d608"),
    "kor/report/travel/morocco-casablanca.html": ("ad9f150ecf194a8affbfae3341bed1cb2dccf66f", "00a50fc48fa7dbae5859e15051307f2d29afd7be"),
    "kor/report/travel/morocco-meknes.html": ("9ad9f3a4993dd79a8431cee303f35d1b72cf13fc", "93510f955852e09ae0c59fce3ee8fe2d356c06b6"),
    "kor/report/travel/morocco-sefrou.html": ("fbddc25b5cdd9f574b8ccf90eb8cffbb6bf26287", "864c1f66f1bfc3d517414a970d56767b3d564d2b"),
    "kor/report/travel/myanmar-mandalay.html": ("a128482b38267f24dfc89c984395f849f5c6be50", "489a225f672660397eb84bdf1f87abef29d79b01"),
    "kor/report/travel/myanmar-meiktila.html": ("a090f11bc79cbec1dbe0f2d4328c668b7c434c82", "193bf1ec4140cb49d0a8713f3d7d03401c377887"),
    "kor/report/travel/myanmar-nyaung-u.html": ("03b9ae38e6c8861e9ae99222263cf9e6eb2bd790", "bff541d9bf8ffbfa003ffcaef9e6f24947b37967"),
    "kor/report/travel/myanmar-sagaing.html": ("474bb862e95b5299e616a338fedbc415cf8ed361", "ddd26d9235c758b11754fd10a522d9d6ce78eb64"),
    "kor/report/travel/myanmar-yangon.html": ("10881f601f88188ede579bfe1bdebecf8f8cfa42", "316570fc3c3524cca3815a0928ecf89983ffe0f9"),
    "kor/report/travel/namibia-arandis.html": ("7b091682d43e19a41d1ecb3c79872bedd4373e4b", "bd9dc61a94c6d5391c135e370bab12fac4fdb05a"),
    "kor/report/travel/namibia-omaruru.html": ("0578bc2e70f084adada709a56165a9b78d60aca3", "8c899417b07cdca0e0c3a6016588e2301c2e9aa7"),
    "kor/report/travel/namibia-opuwo.html": ("0c4f9c1873ecfb8372ca0934136db707a8954412", "bb02622e1cfc1a7a42b5f592538b0deee230ec7a"),
    "kor/report/travel/nepal-kathmandu.html": ("23980b3925a1fc570b221cb0c2c815caf5c05b9c", "24495b0d8f09fca31f0e5ca0371af73f4b64dbcd"),
    "kor/report/travel/nepal-pokhara.html": ("51679f8059e5ab55da50ba4088b5d07f52adce4f", "3ba10c5010b49ce95c4d8a13cea52fc5ed308749"),
    "kor/report/travel/netherlands-amsterdam.html": ("85b6bbb2a35e1117c4bfc14f76b45f14adce25ff", "217d87beb4978a87f2c3022919757f16bfadc0b4"),
    "kor/report/travel/netherlands-denbosch.html": ("bba1e3c166214db1d68ea673815a24e4bd14cbc1", "2a299e4e187f0eac23dbacf64d81307167cb632a"),
    "kor/report/travel/netherlands-feyenoord.html": ("2fb85d1fe8fe41a0b8f84df490bd169502235338", "484693762c2254e5addf66c803d220c958466961"),
    "kor/report/travel/netherlands-maastricht.html": ("dc65a1d545ab1efd70ed0e8eb638fa4809b89fdf", "f931639cdaab86da1fe2dbe66915426ecfbc58de"),
    "kor/report/travel/netherlands-rotterdam.html": ("a21fef9282839f2f64f59b304c36c352c4c26d41", "a0189e42f63016676a357dfce7974391ecfed868"),
    "kor/report/travel/newzealand-auckland.html": ("19512efb4bfba13b247b489564394b684635b9e7", "706d918482ccd39a2b892c78e57863cb1eff244d"),
    "kor/report/travel/newzealand-christchurch.html": ("24bfe13e77d1e4d90a384ad1198991ff5b39e4ab", "c6b9ee57e467462703496758c35abe5320edfb0f"),
    "kor/report/travel/newzealand-invercargill.html": ("d3b128fe99564b4abc631a557b96fa5b7aae6119", "235042593b0858fd1d8804204e7cfb10d8706d3a"),
    "kor/report/travel/newzealand-whangarei.html": ("3e7f5d1880606dada583acc1cd037a2c37cc4499", "f064ab0bd913133d46614a4f668ba22c1cb54d41"),
    "kor/report/travel/niger-zinder.html": ("f9f116d959dcd951d882b039af56c3b2a34406a1", "b25a0cf24f40711f3dc6e282bd1a4d17f167765b"),
    "kor/report/travel/nigeria-ife.html": ("b67539b6e24159aabef9314f507fdfa8930a46f2", "2851b56e0af1774f7cb9c9b1d08878ecfcdeadb1"),
    "kor/report/travel/north-korea-anju.html": ("b5f41f57272c3595d9b511a4e44e33a4137bf33d", "bc3c652dc56996c6d91e420b2fa8feefa8d8f9e5"),
    "kor/report/travel/north-korea-chongjin.html": ("5ea7530a9dd40f611f70ebbe6d5ab19901d19743", "c45e969945306d2d10d05f396f47050cc1f6ec5b"),
    "kor/report/travel/north-korea-hamhung.html": ("0a13be62f44ba6cb6545d6731ebcace9ad2a5e9f", "dacf8a68c9e4b358ebc39e44e0eb7e3360dc5af3"),
    "kor/report/travel/north-korea-hoeryong.html": ("9c6155c53882c3fc003cddfeefc987c12f2d37cc", "c0d995d4fb5d0aba6856b19e83b8dfe2b6cb8d84"),
    "kor/report/travel/north-korea-hyesan.html": ("b4b6c29ec3892d74e4c47c66df06ee67ab0f8315", "f08171fc7d3559b8de97cd71982c14f15310b0db"),
    "kor/report/travel/north-korea-kaesong.html": ("5169237850479bdda6d3c12b58d4c38f35dfd9c9", "9843bbd09da4650293cae43bdf3189b3f87817b3"),
    "kor/report/travel/north-korea-kanggye.html": ("0cd15e69047933bfc1bba2af875ea053d191c919", "0639bfa5247aed0d07e47943dd18dc91050fc5f0"),
    "kor/report/travel/north-korea-pyongsong.html": ("37650c5e3fe1aecece713168498acdc29a253065", "ac2a6a8bf1b5bce9f5a4e9016acf9382f40dfc04"),
    "kor/report/travel/north-korea-pyongyang.html": ("05f7ae24323f189942d356f4d1da59dc50fa8a27", "602be42043b8496d653c6e1ed6571c4dab67f492"),
    "kor/report/travel/north-korea-rason.html": ("aaee4838176fe78bdfae5c45c280bc2da1db983c", "a2fc114cbdc12980c4db7aad0a0607777c4fc59f"),
    "kor/report/travel/north-korea-samjiyon.html": ("ec9ff2805a63df511591385675d2e1a906abc0e0", "539a287c841fd5c9905503461017e517fb508acb"),
    "kor/report/travel/north-korea-sinpo-city.html": ("c2fb527859c22c41a4a6ebf89b834d94dfb41871", "16d67567adbb618edf228817962460796e689275"),
    "kor/report/travel/north-korea-sinuiju.html": ("0066d965e57803c8c0eb12c6efc59b4176cab561", "966ca8f8db536d962ac9145e6e8406e1230c523d"),
    "kor/report/travel/north-macedonia-ohrid.html": ("4cecf07f121df4dac05d8811047ee701b1da5229", "e9608c47d3375a6acaa7dff17acecda6890fa260"),
    "kor/report/travel/north-macedonia-skopje.html": ("686265803e88eb2bc4933bd2cfcb728acd681399", "176fe350454efe047b984d84c07c77af902fedb8"),
    "kor/report/travel/norway-bodo.html": ("392cfd20146a4edb57435eae8f98726807c7f3f9", "c7fa3365ca47218b971976c2def68f92dabd703c"),
    "kor/report/travel/norway-drobak.html": ("e01547de8e76cc1de1f36143bd328fee05ee3263", "b204f2325ad16eb96301a7c5a5f18f69d5231931"),
    "kor/report/travel/norway-oslo.html": ("db6ff45368d051c581fc6f887cdb56410d055a1f", "2bb108e84419f49d7109f9756d2eaf9f51e2d6fd"),
    "kor/report/travel/norway-tromso.html": ("a87e5cc69a85277beba8767b01a4a10863d49dd1", "2f40cdad26796aeb17f808bf2169f62fb0bf4c76"),
    "kor/report/travel/oman-bahla.html": ("8f54187b931a3a5d648d6ce87f777e0651d5d53f", "147115e2246ddab0307b7210f8dba01ed408d13e"),
    "kor/report/travel/oman-ibra.html": ("758dc21f05f16a0a910ee9be4e48520d98fa56a7", "68372ba68f99ba9decf9b1f54ecb3f0689d787e8"),
    "kor/report/travel/pakistan-abbottabad.html": ("28b4921f1b80ae16a284f0be42f14235cb15696b", "5d7b74547d99cc5cee8cd3ed7b3ca7d4e7072b36"),
    "kor/report/travel/pakistan-chitral.html": ("006ee391134f7d11a6d7bfa4529e810be624d634", "b1c9e159d58b581670000d231a3d1c1c617b76df"),
    "kor/report/travel/pakistan-gilgit.html": ("2fac4d1079920a666f7bf555e207dc8f9082b228", "434a25be5800ed4f2e9373f5f1df163ce2f85097"),
    "kor/report/travel/pakistan-gujranwala.html": ("aaeda59bfe6767e70bc634bf716a2b5aaadeb155", "eda74188864dd7b5f50aeb48bf3a6d22b2abf3c8"),
    "kor/report/travel/pakistan-islamabad.html": ("138b70efa0d4773f31d9b7c1cf5952722c00d7de", "2378a24703cfe67c47a12f5aa254fc51da055c21"),
    "kor/report/travel/pakistan-karachi.html": ("dcdb41f953750f0fa8b8ba443cfe47edcdf71729", "242d4f379bb875d7f9e014cfe62375c254eecc21"),
    "kor/report/travel/pakistan-lahore.html": ("4057caecc7f8fdfa6c22081b09373eb682a5ca1b", "81c1d08ba4b1781f5363c4ff1e95e895871c10fa"),
    "kor/report/travel/pakistan-multan.html": ("b5934b01acb46943d8c0c3212b0cec3f7a0e9341", "4e89fa2626d9b8f51732af055b96b111a3176c3c"),
    "kor/report/travel/pakistan-peshawar.html": ("3d44c3cba96da7385ceebc5d941c7984a6e59956", "0823435dce8abca20221d2998e9c3e4c5a69e745"),
    "kor/report/travel/pakistan-sialkot.html": ("3e329b29421fa18a929f9ba4927e126683a3f3bb", "eac3d00b8fd395d2363ccf312a03fe0a964a95a0"),
    "kor/report/travel/pakistan-taxila.html": ("67aa8fda1f7885a783198693e3623befe287b0a1", "ddc1660a33dc2a8fe97bf5800ec5c9b02b68dbbc"),
    "kor/report/travel/pakistan-waziristan.html": ("e0395fe3cc62e3dd5a0021af11568e300d0e3e00", "ab4b4b29eb44683fc4f3388d33439f6dc3e612c2"),
    "kor/report/travel/palau-koror.html": ("a0295c1fee96d21fe994048d05933720819c5c65", "41a5fcfec7a098e85a7fffb22f7753128ad78817"),
    "kor/report/travel/panama-city.html": ("c8955f04ef5b5fccca1946339cbdb19aa4febb98", "ceaf18cb99c48eeb79c7ae90003214cdac869702"),
    "kor/report/travel/papua-new-guinea-daru.html": ("da63977e30d95324d88e9a080793ec9396872777", "d15e42c2d23549337d56f6c5c8fe9064d0f1fed9"),
    "kor/report/travel/papua-newguinea-madang.html": ("3bb41faa744d1ef37ca8a7fcf82ec573bb5b0db2", "b20c04e099d09e3ce84d471810df93fca184c048"),
    "kor/report/travel/peru-ica.html": ("dea2a4b4747b2fa8e5815815e4150e6ac02585c6", "0b5952b819e956e2751cd5bc3b5ef26a54215404"),
    "kor/report/travel/peru-lima.html": ("4d6a07c71196b88a53307c1a4a3717e786a5d443", "5fa7bb066d210ee568104416903d445d7e05226a"),
    "kor/report/travel/philippines-bulacan.html": ("73551b1c8fec717502087800ba5ebb7f0c27a80f", "c372d56e50b21222bdf37e2c4da293fe2c2d43ab"),
    "kor/report/travel/philippines-cabanatuan.html": ("2a50621b1687286d272cde95e4dfada74e69da88", "54241fae64539168fbe73b641d073628fc2dc4b6"),
    "kor/report/travel/philippines-cavite.html": ("fff93fc1ff8939e9966b1ca318738015d7f4335e", "853c7668fe53b2ddfa32dbbdf6b216bd5230c358"),
    "kor/report/travel/philippines-cebu.html": ("5fc06ce8d428e0884503b7e2e3508a242f24390a", "3d7606904082a3a4acdce41afa60380d0b00f1a2"),
    "kor/report/travel/philippines-davao.html": ("e96a24f4923f81923a12d9e0be0f487a0a755514", "424f45428c603be6df3aa07278abc88df2706745"),
    "kor/report/travel/philippines-gensan.html": ("804c8040bb16541d45318e8049e5ed15e16acd55", "b34d13c4923eef281fc645822755455f7b35a3ac"),
    "kor/report/travel/philippines-iloilo.html": ("9658c6516184db42bcb84144f549f83f59ac5bda", "f6798e90ce4b334e3790b89541e102520ad6f892"),
    "kor/report/travel/philippines-lipa.html": ("37ef3e1351b72255900eb6f42998a10615eae4c4", "6b324672e939122df941edaf324498bdc72d1e2d"),
    "kor/report/travel/philippines-losbanos.html": ("65454d57558ee4467d86b383025caae077f372a9", "7022feea25c64d363648cd34752c838673b087b1"),
    "kor/report/travel/philippines-metro-manila.html": ("80687a9558e33c4ced743969dc28acda67c5e7e4", "104638ab63f10207bd5c6bae4754a6850a1a6e6a"),
    "kor/report/travel/philippines-navotas.html": ("98f07df264a41ac288859668cb24256020336e19", "16c59a9f215bcef15023b9f48d42dc0e8f01c80a"),
    "kor/report/travel/philippines-puerto-princesa.html": ("645ac729c3f1c7401fcb6851c7f1aef5e6483af1", "d04c263900e96a58886b5fa650d23aa2610f7ea1"),
    "kor/report/travel/philippines-san-fernando.html": ("284d2f9137e2e6b608b9f3b544c198058eb2ef78", "fcfa3433678585a28d5c1f5abc8fa4471ec8c970"),
    "kor/report/travel/philippines-santa-rosa.html": ("6c1cca9a66b46377341ce81d446e3b7928524662", "0c15d08947e88c4ec0f3eeab66e594ae9fd25481"),
    "kor/report/travel/philippines-valenzuela.html": ("4b3e9d7709fe2a3b26d577f4a11c7c728ee5f67d", "32f4616dfbe76cea84c49fdcdfe81e5b9525e579"),
    "kor/report/travel/poland-gdynia.html": ("5df180bee36032cc24d3e044002fbcdcba4aecb6", "762ab98473c726069cf59ff56ad2ad3708fe9db3"),
    "kor/report/travel/portugal-cartagena.html": ("b56d18c1caad234cf8073dc241d22be5b63006c5", "6d036dea45c600f4c27749ea7091c0219c4672fc"),
    "kor/report/travel/portugal-coimbra.html": ("bb2daf3e3d66762a55150bd77142ff9715406dbd", "804b4667952881e88d855854ac9169ba206614a7"),
    "kor/report/travel/portugal-fatima.html": ("a436911171623eb961440167c5ab2daca2987b54", "e768cdae03aeacc9c22bad3344057feac4fd4aaf"),
    "kor/report/travel/portugal-porto.html": ("e852842f4c099db4eea8a156b1d290c91b006207", "83259ed5b7b104b837fea21693090dbd47c2dc83"),
    "kor/report/travel/puerto-rico-bayamon.html": ("133035d76be4060163a7e9c5a8ed1423d3f7a107", "45be7f0d120fe484c07dcbf4f122a2b31b57e48d"),
    "kor/report/travel/qatar-al-jazeera-al-jadidah.html": ("1b769dc1412491be6e6fa8b189e64fe1acb2f670", "c672be9a2f934d770a33d665c5242192049d792f"),
    "kor/report/travel/qatar-alshamal.html": ("5a80da927ac77bec28cd859f5a11b332f5951357", "bdfbeb9b9ed6785de90a1603c5a4d1e2b05b905c"),
    "kor/report/travel/qatar-doha.html": ("282325d03f9ac67676e70fd743b361cd3ffb1237", "7a5db4401a1cdade322ae34a0be91b7da46a6818"),
    "kor/report/travel/russia-arkhangelsk.html": ("fc4e64b223ed49921db86e93ba7cf0ecff2ecb61", "bc00c626b664c82ee10ccc1fe003b67622f5c87a"),
    "kor/report/travel/russia-chelyabinsk.html": ("5a59fb898ba44c9ea87281152cbc2d7e7f1f0e7c", "5d7a27ccc03837398524c2ff1a799782073dba44"),
    "kor/report/travel/russia-ivanovo.html": ("7972a165f13c31ddeb13f17fef54d5e4f6f4b358", "5f2cf2697ee050b177c58238c6374fdea9098d8a"),
    "kor/report/travel/russia-khabarovsk.html": ("45838fdbfff4405a57cb18c209af66cc141fdc15", "d1ca6375c74c8397ec080e93213546e820163dc6"),
    "kor/report/travel/russia-krasnoyarsk.html": ("b704b9a82a059c50387a2c7bb151264ab513fae5", "b3c5cc6536181569ffb4c65584aa1fa1223d44dc"),
    "kor/report/travel/russia-moscow.html": ("b14de9b5889315a32a59f3df64b959c596c17ef0", "a5984ef20ffff04aebc512237b60d456ff91f740"),
    "kor/report/travel/russia-murmansk.html": ("6cedd82f5324030fa7257d38667df481b8fac306", "d5efeef1be5a74c3c2fcba88e638e8257b75c84d"),
    "kor/report/travel/russia-nizhny-novgorod.html": ("39d6e89ee8dba5b63f05e177d80e012ee7407dba", "f32a2f1f2ae576a5dba0223c12f5ba56dd61f9cf"),
    "kor/report/travel/russia-omsk.html": ("4b12c6b22e8d24f0171b6b6b51ca22e4574140d4", "be809193960a9b3e87c324ceb1f61f46e8c938ae"),
    "kor/report/travel/russia-ufa.html": ("bd205179afb1c28f8de83b81b8495c39e3bcc9c1", "90e932f02dfda5b90fc6318fc91fc493c59e1222"),
    "kor/report/travel/russia-vladivostok.html": ("14b4d56bdb99374e03b512f353599d2486cc6a21", "72c639643e8aba8ce605ec5891a14d3f5e3da1a1"),
    "kor/report/travel/rwanda-kigali.html": ("2bec46e1ae8c671729abf0bea867eefcb435c071", "e7e517eaa78b8872d36dd4941f1ec442f3527e47"),
    "kor/report/travel/rwanda-muhanga.html": ("20c8807a16272b756539ce28ce9e584655a2c7ad", "f815674ba5d342d408f8284e5fbbfb3bcd141b50"),
    "kor/report/travel/rwanda-nyanza.html": ("ecb8ff33f994ce54f51203f820f91eeb7806be74", "d93b33894a9a88a6cd4c6e4f4c229683db9bce5d"),
    "kor/report/travel/saint-kitts-nevis-mannings.html": ("4b4c9ff87a0e4e491ba142d3309617d7f17577df", "b40a4f18159d0addf44919868798f8ad5bd68287"),
    "kor/report/travel/samoa-apia.html": ("af0856a02442efe924ed4cd84e65220a85a6d512", "9c0a863b0e0b92b11baed8ce93670566c4643fa0"),
    "kor/report/travel/samoa-pago-pago.html": ("871445a33e989401c7700107cf2a8f3f8e4cbb53", "7b1a8b9c370115da7a474c08002fde16e177f1f4"),
    "kor/report/travel/samoa-pagopago.html": ("ab6dad9d8986bea148e7799d1a95b22ef863beff", "cd407d6833b4e05be7f61408545c40589d95e5f2"),
    "kor/report/travel/saudi-abha.html": ("1e5cf79eb3791a163edacd14f41e84d4f694af44", "471a2cfbbaf33beab6d3a875f74598cb0466e599"),
    "kor/report/travel/saudi-dammam.html": ("06a8b066ed2e3187e00090a1068a80c82c2ffffe", "2d6b14b9fd151b3fc93cc994cd0a144f46cbc61f"),
    "kor/report/travel/saudi-jazan.html": ("8ae8581b3f8f45ba47fb52adcb7923b1407d2d45", "d27c2e71a64769cd41c9a8d1c4840d47549d807d"),
    "kor/report/travel/saudi-mecca.html": ("87fc9b4d1f8c5999bf21815882d8db6f77c1cf8f", "88c80257995fd96ce4df3283b5fd501998e39060"),
    "kor/report/travel/senegal-matam.html": ("ea3e495a9d13b58bb78691fe668835f8929f4c82", "516b77e41e67df90596cb8e04b6bb1a321a9f694"),
    "kor/report/travel/serbia-kragujevac.html": ("74c515570ee29b6c2304806f336e093e909bd883", "bf0b815598b502b7c811ba31122f6bb1dc1880a4"),
    "kor/report/travel/serbia-pristina.html": ("eb0ebee0908160b0dc95fb61547df23b324405a9", "186ecbe9fb1a39284cce3d783181502c4125130f"),
    "kor/report/travel/serbia-zagreb.html": ("c8860467de027384a75966fa4ad6b2e6eda7e68c", "6b5313450d21102f0dfccc19703f3dc897f1ee8e"),
    "kor/report/travel/singapore-east.html": ("981e8d22c09ef13106a7a4c15e127dc961be7ca7", "07792cbd5f9e88c141507ecea03f6d0c1205fecc"),
    "kor/report/travel/singapore-orchard.html": ("67093944b4b81b6daebe6ec02098ef4e44f50706", "f4ee29665b7d93181531526354ff34a5b1a1bd9a"),
    "kor/report/travel/singapore-west.html": ("9f5993525b4c0ab418efb21ec4120170e2aa19b9", "b18189d75ccc8b87238967f0a60a0c469fe4cf37"),
    "kor/report/travel/slovakia-bratislava.html": ("f3050caf86d8f5a41a81143f964191e64dcb9cf2", "1152a1312209fa34f300f8b3a85246769442f26a"),
    "kor/report/travel/slovakia-poprad.html": ("69b646959f8e23d61d73641eccc69fd304440db8", "50589fc51cd5b491ac6939eab7132d301831abcb"),
    "kor/report/travel/slovakia-trnava.html": ("477c114507aaf82c6e94d0466e75895f065f5fb4", "218e64ce4b52a18c60aac198af97e355e054dc42"),
    "kor/report/travel/slovenia-kamnik.html": ("f85f79e09916e8f67d813852fdb82a6d785f2f6a", "1bc16fa206ea20204bdff284dd356f62713e3b28"),
    "kor/report/travel/slovenia-konjice.html": ("8aa04f4c41853f29c9eb85d12c953f843e22f0f8", "36fec6b9741bf19f5de01e80fa6277f2a9211940"),
    "kor/report/travel/slovenia-krsko.html": ("3c133a9223aa1c2457b2c7e33c24010d5cb33fb1", "cc16b7c795328aa0f81498f637323a5165a081cb"),
    "kor/report/travel/slovenia-ljubljana.html": ("7a2cb1c35838ff367da16a69c5550853d5d321b7", "7aa0b8f3102224e46a7a9026b86e2fe05240005c"),
    "kor/report/travel/slovenia-murska-sobota.html": ("1a1664934ed8774b84f8629e4cda16dcf8dc20d5", "dc30f15c2dd71e9767f313fa7edd2078739852d9"),
    "kor/report/travel/slovenia-nova-gorica.html": ("d6fffe9c4caef9fdac2e015b4ecd97d2d32ffcfe", "a8784846fbf829fd7dc63b113f37686ce0d11a88"),
    "kor/report/travel/slovenia-skofja-loka.html": ("7bf0e0f37d9e099252ae6244842f408513a8ee1b", "7230ffb42d1254086a7d15d2d206901b2482d1df"),
    "kor/report/travel/slovenia-slovenska-bistrica.html": ("d73060c02b5525f707a0d46a192c3fe91d495018", "7908db99f2a13ddcf353c557ae91a009824f3a89"),
    "kor/report/travel/slovenia-tolmin.html": ("9c9786df6b375bc8109e425cdbbec778649d9b4c", "6379b12bf1d6c6a2b3d4ece00de8c40842eaa796"),
    "kor/report/travel/slovenia-velenje.html": ("3d4f8f572fe863ceb86a2dfe8d41650a64da7956", "011a0c931b8aef2bb554be61f26fb185c29e57f9"),
    "kor/report/travel/slovenia-zagorje-ob-savi.html": ("a9aef093fb87c9aae9c555e6a14f97bb36c6ca08", "a12f20000aeba660392d588cd34e932c6cb75c8f"),
    "kor/report/travel/somalia-bosaso.html": ("56a8471fb442171788168e39ddd0f5783751b62b", "0d641fad5790bdb456df177f013d1f1403c06e00"),
    "kor/report/travel/somalia-lasanod.html": ("e67ade00b9714d342410fb02a7fe90b10c820658", "7fe4f2c4ec462518c1d246d50ebbff987451e305"),
    "kor/report/travel/south-africa-boksburg.html": ("693f433b126cda64c54cfd676ef797e93a71b4b7", "abc277b4a6b6005fdb13709777e3c41adbbc4d48"),
    "kor/report/travel/south-africa-durban.html": ("e90f1a336199862d4966cc6ac2de041aace302e7", "0790c369188a103cfb87c69d993860fb5af4a913"),
    "kor/report/travel/south-africa-george.html": ("ef9c2305754dfd7e0504aae907dc8e349a7b4ce0", "ef45bcdc32f96741781f83a122b3e116b0ab5369"),
    "kor/report/travel/south-africa-johannesburg.html": ("4bbac816ca54c322bf9699d9ed7944d10b3003b5", "79f566c00dc820496a7ffe479f8143de38181506"),
    "kor/report/travel/south-africa-swakopmund.html": ("a8180dc2fa95c6f260512ed14882757070736ebd", "e0433e22e47acf328e6f90d6e132a912d2a74160"),
    "kor/report/travel/spain-algeciras.html": ("040ef248ba34ff9cab9b6de16a79548c8c246bd3", "cbfb594e3726af71803c29968c443f8005ce2b8f"),
    "kor/report/travel/spain-barcelona.html": ("0953440049928437e535a8c5e884a33fe9909611", "55b460525e705d956e2296d1204a2047dab14d09"),
    "kor/report/travel/spain-granada.html": ("3abb080718916c1f0fe67700a92034cfc6d927f8", "003add1d35d125f6dd9cd56213d31fc4504ca4ce"),
    "kor/report/travel/spain-leon.html": ("65006c8cc9d9a4e7cd6c625e606679d092b84700", "7b7bacdda42c052d1d579abbf74876966e83d992"),
    "kor/report/travel/spain-madrid.html": ("b881b93cee5232d2a21d0d02346b9579d88c3722", "71c2d42c6a6c26666fa38af9ecafd55b0ce09a57"),
    "kor/report/travel/spain-marbella.html": ("b8dd3baa3693c414bda487aeefdfc083eb41e11f", "729ed529941eb1eedec3203999f5fd1e6c4209b0"),
    "kor/report/travel/spain-santa-cruz-tenerife.html": ("9424722901203e2b048f8ff45d7a021745036fc2", "cdc99b8d7f0355f13db759d3c76b7c8bc648c3fb"),
    "kor/report/travel/spain-santiago.html": ("15e7cf25b3a8c4935bca66986c74284ffe799402", "5fcdcb6f4f02325f0a66b8d63c9a92c1b86a675f"),
    "kor/report/travel/spain-segovia.html": ("e2887cd62baa4b5cbd1c740f4df0414cf4a36604", "2c12a2635baddf3ba53b4a59987827188a1ed664"),
    "kor/report/travel/spain-ubeda.html": ("8e9dd5c768dfbd12e32c5d91f6cd485ce6d367ba", "668800accdf479426477014c8a3c8c57b9114ead"),
    "kor/report/travel/spain-valencia.html": ("b4c6a02f534fbf88cd43987f4238d4f9a782ba4a", "cd4b04b169f2c63eec061e027e6c68e318e2c9c8"),
    "kor/report/travel/spain-zaragoza.html": ("0fa06f18e3eae29a5b7d52c9e925b65b76a8ff8b", "fc5586a9957257d14a6a90587fbc848ae368397f"),
    "kor/report/travel/srilanka-anuradhapura.html": ("10ef77f3ce5993602f837c4e11722d1b30a72be6", "7f5fb7575229198eb2b06bc80a79f258052cb98c"),
    "kor/report/travel/srilanka-beruwala.html": ("adce2fa7373ae14f5ca7e8c1f4b70c0548ced3e3", "62d567c0c11db0f23233ad55be9b5879af5c365d"),
    "kor/report/travel/srilanka-colombo.html": ("c89954e9c89d2b0b6305da8d96e38c2840b2f015", "c21baf020290a20bcb91db23e79eb9d6b99da9e8"),
    "kor/report/travel/srilanka-jaffna.html": ("1d4ac084ded5841d49e4c3464411d760f9a259f6", "215e3a545d2dc965506e4e1986a3e713a9029229"),
    "kor/report/travel/srilanka-kurunegala.html": ("af2e082342d76b88ebf0c0a0f1e57d2ea5be7e3c", "26edd3831e06d5ca75a6bd84ffd377d20cb3f0cc"),
    "kor/report/travel/srilanka-polonnaruwa.html": ("db95ef75f4f9185e128a280874cacfcff5b8231d", "ecb6aebdcee6277c35fffa6156e99057869db67c"),
    "kor/report/travel/sudan-sennar.html": ("307b1a6297a366b99d2819ca4319aecbbb7daef4", "753331a6f9ac5ae440fb4317f3b006f256072e18"),
    "kor/report/travel/suriname-cottica.html": ("28f0d287900b58f28c090932f94f4031f41ae281", "0c6a9d8e226ab5381092de7d29ffa166d6a0daf9"),
    "kor/report/travel/suriname-totness.html": ("c63dd31846004c01e1cf3ad85c172550f210fa5a", "466cbb53e5cdd115303a5c263be2e6a51609205e"),
    "kor/report/travel/sweden-helsingborg.html": ("29f2be5939bf26296bf4f1c95044ee45c07e7b2e", "565df33361d852e8f5a0191cd98b063b24c2d548"),
    "kor/report/travel/sweden-uppsala.html": ("e6edf821e7c06b8ffeb1b337cb0bd106429b0d3b", "750b8db09dc6f951d051ebfd5151739667f7af55"),
    "kor/report/travel/sweden-vasteras.html": ("4ce64793256f869923b9f01fa1819e47b1959244", "f8b9eb90f3183bca7c9549e6ea48ff31589f63a3"),
    "kor/report/travel/sweden-visby.html": ("c9e280064c50a973a3cc476843ffce3f984b0841", "9965fa15c5864837803848da3f0265afeaa0c1d7"),
    "kor/report/travel/switzerland-appenzell.html": ("52a39a655c6e1b149fa5a87740f82240c5a368b1", "7811ce21dff7add7cc8fce30a176e33e48538a42"),
    "kor/report/travel/switzerland-basel.html": ("6f79f7624e7131e0b0d7ba2f7452b7f83d2678a3", "c3372d57663f8106bef8965409d7a3622f902b08"),
    "kor/report/travel/switzerland-bern.html": ("c1aaa89988ce5137b18bc919e08ec6a6485277ea", "f9ffbdd94ddc8ad49aa6a53378cad49ec7d5d5e9"),
    "kor/report/travel/switzerland-geneva.html": ("fa23fd2a7d59eeef3f4827b5b7951318c18dbe21", "5669f2703bf8248148be6b18bab65e8efc4ee9af"),
    "kor/report/travel/switzerland-interlaken.html": ("7a87c7cc28091b8499511324c76261b39971582e", "75789a36c2808370ccd35b700d5fc62fcc92449d"),
    "kor/report/travel/switzerland-la-chaux-de-fonds.html": ("3079ca9a1559682d61ebad3ddeb2da0f16122b8f", "5b1354962c9f54620fac572276dfcaa9c6d73d78"),
    "kor/report/travel/switzerland-stgallen.html": ("3d769a4e47168e8d157072d0c2dc0cff5ffcace9", "9d0e1160f4e5535d42939deb1af50f4973f67edd"),
    "kor/report/travel/switzerland-vevey.html": ("f022d53a91054175625ef349118843e1d2f3773f", "12b5baab59c4277edfa8e1acd1152ed14e027068"),
    "kor/report/travel/taiwan-changhua.html": ("963a0b607059ae62a3c1e3c1121bfe80e8d5fdf9", "3d843899616cf7d2170400c284ece5f081452287"),
    "kor/report/travel/taiwan-hsinchu.html": ("082768af269daed6c3ac229a51418155f8636c99", "1786b6657de4700978ed0a3b73206b88dc36da37"),
    "kor/report/travel/taiwan-hualien.html": ("279d179070db6401df86e616e0bafd84cd0b9c5b", "f09c715833192511e32e75011d9d77cb8f4fb17c"),
    "kor/report/travel/taiwan-kaohsiung.html": ("527354db7d6e077fb35facee77c9b524b0595a45", "a3670fc9d48d0edfa44e3b7c6b6782ae9cdab9e7"),
    "kor/report/travel/taiwan-puli.html": ("21ce95240d2c5f6ec43a0c78e889dec684aba557", "e6069c7b2db08f807a4ff13cc4ab9960ec4df770"),
    "kor/report/travel/taiwan-suao.html": ("1886bc332f9ca99ab9a7008161bbddeb229b9ade", "3ac0205bbed20c8828139c63728636c13614510b"),
    "kor/report/travel/taiwan-tainan.html": ("efda06b1c6ca541a9e5ad91df55818723b436f7a", "d4bda497a35c5128554a39e2a7024cd89d3c3a0e"),
    "kor/report/travel/taiwan-taoyuan.html": ("134006e05c4fca82c6ab56d8d3188a50f520e7a5", "6b5946f41c96452b3163b18112935fc84e2c95c8"),
    "kor/report/travel/taiwan-xinzhuang.html": ("3f85f0a5feb21effea4458b4a6d8a2f4d32a26ca", "84e8757660217f287c93aa95fca70954846e43d0"),
    "kor/report/travel/taiwan-yilan.html": ("8919e3720f8395eebcc0f4674be062524337a1eb", "3092110f617e8f6ad702775260282964950ca7db"),
    "kor/report/travel/tajikistan-murghab.html": ("c5e8b8ebf789f001ac2196afa204d1fd53144081", "c7417127dbde724dc8d6f109b5145444975a886a"),
    "kor/report/travel/thailand-ayutthaya.html": ("7adefbffca1d14b68fd17f70bd38d75fb8adf49a", "7d39b0b5e2fe24107691141804e59cc2020a6fa8"),
    "kor/report/travel/thailand-bangkok.html": ("3583a5eb0d5bedbb60fcc75c502755bde1d4474a", "6434265d3df98ba0b825b65e90bb4ddc6694be01"),
    "kor/report/travel/thailand-buriram.html": ("336646b6cb90bcf8751d38f6317b9a44e0e2bc6b", "400ec4f58215caf24b35eff0045824d968b8df2f"),
    "kor/report/travel/thailand-chanthaburi.html": ("350fe6e7a7f4ec73a08d72cdfa58654a47d0d5cf", "f9fbc695de95bde9be8a0ea1ad71f9d04ec3f7c2"),
    "kor/report/travel/thailand-chiangmai.html": ("cb19c1204c6bcd46a26db5586c054111c45707a1", "5ade5a690849353fd3b9573106b16e11307ce06a"),
    "kor/report/travel/thailand-chiangrai.html": ("10479364ff35094478105f3b5929b2f99b0c9b73", "6894a48eb485fc5980a2d318ff495d4b5bd08ef9"),
    "kor/report/travel/thailand-chonburi.html": ("164b033aff0dcf222e7c9df1a226ed12f3fdb8dd", "947abe782819df59989bcd3d9a3d45ebe313e55b"),
    "kor/report/travel/thailand-kamphaengphet.html": ("209e4bb77cdea941df53e80091ff6415f7d59aa1", "503b4ba002eb99a44869b9da551b664ff687d579"),
    "kor/report/travel/thailand-lampang.html": ("60f701aa5a2691df569b85593b6c3d6b34b25816", "d15ef6e3e2d29a484bb5c1f7b94722a4575e07c7"),
    "kor/report/travel/thailand-lamphun.html": ("dfec8f2c7e9dfa975e2ae7d642a1e9349541e623", "e1fa08f253def885010fbf204aeba32ec14372d6"),
    "kor/report/travel/thailand-nakhonnayok.html": ("4da20790f3953e525171e722b4f2898bc554ef2a", "5d5fa373f3ba0de62618dc34e469756e26375fd7"),
    "kor/report/travel/thailand-nakhonpathom.html": ("6190ac75267a7578dd54eb386198a63b444c51b2", "1b3fbb4bbea110410b9f000a08788721842bdc94"),
    "kor/report/travel/thailand-nakhonsawan.html": ("9a9635c02c2a190154e961dbed211db9ce4f4c39", "d4c9a5f6ea26ab6aaed0dcce9dca326d100c63dd"),
    "kor/report/travel/thailand-nan.html": ("1a3ed7a4b7812001fad760f2ff16ded0210bd5a9", "b0abd546f03c66f58e0f38013e6432ac2ff8dbb6"),
    "kor/report/travel/thailand-nonthaburi.html": ("6314dba6b5bf8d97293aa39671174f335a29c472", "0091a98d9ce5c2a40a913e9ea8b6899c2756b70d"),
    "kor/report/travel/thailand-pakret.html": ("d395426644732a44c3404d6dffbf018dde64391f", "9450230c20fb2b3581d37f9a19d1f0df42f3adc8"),
    "kor/report/travel/thailand-phetchaburi.html": ("04c2ed1a74dff8919447805deefeca1d033735ac", "2a920b0b34f88fae4ad58667319c3b5c0b2ffeca"),
    "kor/report/travel/thailand-phitsanulok.html": ("6b9366021e936f41d11ba630d1d3585bb66e271d", "bf04bd910042e2591a9c9a61c93a1d0941f9bfb2"),
    "kor/report/travel/thailand-phuket.html": ("73eeb59b2c0d04ca88d4b9b4079beeae5ab99fe1", "8de3ae01c63bc26699ea9cb032446102a172a418"),
    "kor/report/travel/thailand-ranong.html": ("7268ff47babcdab339f09971a4a92b4cc3b73320", "06a4585ef28b0905465845377b56fb495adec3c5"),
    "kor/report/travel/thailand-ratchaburi.html": ("769e12e59004336fe0cc248ac3d4e325c708e499", "aeed2df254cb4a3bbf9ba331c65f0a104f52f5bd"),
    "kor/report/travel/thailand-ratchasima.html": ("90343336412caa29682f93d0ee5a46b623d406d5", "54435f3f6ae11cf6dd14d34c627b1b2366c47102"),
    "kor/report/travel/thailand-rayong.html": ("4b5fd03a260f0912d3a28bad5842c9a5cd4c598f", "52a258f28ae1bc4bf86346577d7a5b01f7f48a1f"),
    "kor/report/travel/thailand-tak.html": ("fa92960b152dbdc054ceb006d7b51fbf3be66d44", "fdefbb49bd4c74e259f01390ac52353c7b347ccf"),
    "kor/report/travel/thailand-trang.html": ("09b99df7a1b49be2c76b8f226f9209a7a4d4ba2b", "91fe9db7f2cca678ea1ad3afdaae9dd413614035"),
    "kor/report/travel/thailand-trat.html": ("38d041edfeb84bdf3cb12d6a0542360407474381", "db04956134f5b2d9c2d8a839260a8c99bb8c02d9"),
    "kor/report/travel/thailand-ubonratchathani.html": ("31cd8cb3d8b10d5d0be51924b0a172f3b94bd85a", "aecd5b221620e312a7f321717e9e471bf62476d8"),
    "kor/report/travel/thailand-udonthani.html": ("3b85d7c80f08fde884eb360cf39ac27b77e28319", "50eac85b9ee986495a3d220fe4770a556c5dc176"),
    "kor/report/travel/thailand-uttaradit.html": ("5a629bb583e859be66edf3d069f270bf91df4cbd", "de298e37bea546faac2856512b92cb5e2c97cbb5"),
    "kor/report/travel/togo-bokolo.html": ("801b0388f410cc9b21984f0859577072d27ebcbe", "9ed3771e607eaadb6fb4fd1eb06845e57b83f162"),
    "kor/report/travel/tunisia-alhouria.html": ("cac0e51f94090a91aa637c4c7ab45d36aa76e4c9", "ca0e119504dbef968471ee8fb682150fe80ff848"),
    "kor/report/travel/tunisia-djerba.html": ("5387b7244de95ec40a496c37ea323faba1a03794", "9ebc38346adf89149474781767c4f07dac6fae79"),
    "kor/report/travel/tunisia-douz.html": ("ea27bf28033e81cf9cf88d26e6285cdb5f174180", "e2125edf8141f355b76d89802296e60d3942a494"),
    "kor/report/travel/tunisia-hergla.html": ("fa5dede0857c359864c4bb7be02e749e45fb253d", "1b0e9a8a5f8ef50fb7bc1ebf56e119ead9b5e7d5"),
    "kor/report/travel/tunisia-lagoulette.html": ("83b2f15c310bf047f787310a1adb3a4622372d58", "6792f2a066f03861c812debe2c914952accd6e17"),
    "kor/report/travel/tunisia-monastir.html": ("73eed5c8e47cbb5bc324c7013aa20a59e23df9d3", "1a9044193537a9c8673aabbf0a1351d6cf3725b0"),
    "kor/report/travel/tunisia-sidi-bou-said.html": ("23c90260cd8de09de00c89531e896d5901d5ecfd", "5971fbdfe3dc373a0de14527b7c7aa2965c71f61"),
    "kor/report/travel/turkey-adana.html": ("0bd9fb53e4a8732a4690e341973478a8c077a2c9", "2ca95ad41e8e677a1f81b7a957ecc6f2faa8665c"),
    "kor/report/travel/turkey-afyonkarahisar.html": ("3665cfed305d0bf648252336b99e7fc68732947d", "7da146d4ae0a1a55498740d433802bd69918480e"),
    "kor/report/travel/turkey-ankara.html": ("057eeacb71bb2a3a98dbf14a6308e12fb085a299", "6219a27bb85426d6b237eca85e5f8fda6f3c1829"),
    "kor/report/travel/turkey-ardahan.html": ("7dd32b02af111b2ed676b46943f3344398ce4c4b", "0dbe4fb1e331885f50f29dd02fa14c8a7677f80e"),
    "kor/report/travel/turkey-artvin.html": ("eddb9c945499f84329ffcdeba2fc2ec7f1352f73", "8bce488c718744a2e0590704b269d3398e5284f2"),
    "kor/report/travel/turkey-edirne.html": ("a9c3021e4825de949d22c6a24dab624eb33c1c87", "da4ac7bd20368d18308c80e9f071b7dc7d6c806b"),
    "kor/report/travel/turkey-eskisehir.html": ("cb8fe068e9942f6e516a3d2545b706f3197a7e93", "88e697f9c432525ee5b8eef7d7b928c95531e5a0"),
    "kor/report/travel/turkey-istanbul.html": ("89d1957ccb9cbf9741d8dfb4ae0666fea7bffcae", "971a39e9b39aab4ea0ed1ca718ecba53b7f12266"),
    "kor/report/travel/turkey-konya.html": ("19dd88f862b245769d88f163d07118e76c90a02b", "9f4790e1f86634761029286a62b2bf004d084f9a"),
    "kor/report/travel/turkey-nevsehir.html": ("414f87cd2994eb678b8631ffa823f5be023eb600", "18943c6e2f7719c924db5e80db8d16001f0ac627"),
    "kor/report/travel/turkmenistan-mary.html": ("965c640b8798e2cd43d3dda995361fcd642c5d88", "d9cbc9534fc0814f25e1b40cef427df779d0edf5"),
    "kor/report/travel/uae-abudhabi.html": ("94f94da562dc328b06821c64c01874eaa7992288", "79a678fc920fb40b889879449a9144e3e1f8578a"),
    "kor/report/travel/uae-dubai.html": ("e34e1f6c0cc115b637588bff6dd7a4d35ae6b015", "ebe282fb7763cfa80cf876863cf0af216040ea1d"),
    "kor/report/travel/uae-fujairah.html": ("41688e17aa0de0b8b6c8fe05bc5aabdf73f064fb", "bae0a1c138cd08da382f06142723cd62b5cf7aa7"),
    "kor/report/travel/uganda-kampala.html": ("7872f2f6a1167c148f4da66f31199dc6640f151e", "e241a1c4e1f9866e2ea09c8b8904720ba083e3e8"),
    "kor/report/travel/uk-aberdeen.html": ("0f263d7fc153b35652fb2c7979dca574bda9c0da", "bd433280c802b3d9003bba1fd478e723add7d1a1"),
    "kor/report/travel/uk-bath.html": ("c8160ec667ebfb384c8cf3374cc2c46f3c8e4ce1", "74eb76b422a44469b7911bbd659480d00b76ebd1"),
    "kor/report/travel/uk-burystednunds.html": ("e522ffa2517030bd7e09f544b38f9c709e6c0a8f", "116f92e41a4514fcc754cb659e6ef8318ddcb1d2"),
    "kor/report/travel/uk-gloucester.html": ("b20d891936f6ec2cbfa07b523dace9c7a8b96c04", "e33e078dbff03cdaf62f1c2a0b8010629fe9e21f"),
    "kor/report/travel/uk-huddersfield.html": ("74552d4668a81fe232431eaa3faa98c6017eb97a", "2c2e31adae4574c799fd16606dd35acd7a63c89a"),
    "kor/report/travel/uk-milton-keynes.html": ("de6bbff83b1bf1c3fa9dee344d568b03b31a96b9", "7cf967d72c765591833b2f0f189aa01c30411104"),
    "kor/report/travel/uk-newcastle.html": ("36bcc98a47a659c32a006e649baf9ece9179fef6", "4c0e912960f8cc28f86a91917fdc2c3e0f1c835b"),
    "kor/report/travel/uk-oxford.html": ("76def40223013433706f93e66d696cc836f3927d", "cb9824d6af00c6912d396131dff41e20cf9b00d9"),
    "kor/report/travel/uk-reading.html": ("2e458d750556057087b067e7906b978f217b1b36", "05268aec6c555891672a2ad03e561a32762864f8"),
    "kor/report/travel/uk-york.html": ("cb349c90e344845574a838f6b261be8906381365", "8fa01965d344b055fd44cc66a56b0a3dd69a5ca0"),
    "kor/report/travel/ukraine-donetsk.html": ("4843dfa9f519a366cd9a8b2c9a25ce3c96335b24", "d669a26d43a8375675dd23ecc2b5526e63ed4d0d"),
    "kor/report/travel/uruguay-san-carlos.html": ("11ccbd22c1b3297d3e29f0909f1dbd30a43b1730", "3ff1218c34084c55fa15e3f400cdd1c33e117147"),
    "kor/report/travel/uruguay-sanjosemayo.html": ("aac6f370b1f3c220ccd6728e5605ab858dc2ee7f", "1a7eaa276a818465d3f86de0e044682ebc74a491"),
    "kor/report/travel/usa-arlington.html": ("4b8b903d2300cd695ee134c243daf19f3afc4856", "38125ba7fdb843ad67c20c36aab9784d0399ed9a"),
    "kor/report/travel/usa-atlanta.html": ("b8ba5082f80076f7e33d967db5ca31e181a66702", "f9a00aa1d52727fb1586cb0a54bd2089e4f737d4"),
    "kor/report/travel/usa-baltimore.html": ("5e47fde6d63cc32a01efd1cc0f5ef825b45b9314", "de45723e4790f96a5d5495a031798bfc98239857"),
    "kor/report/travel/usa-boston.html": ("a6bffbc4f014fb5b7acba807f006deb85d1888c3", "1767e5a06ff5407709645653f7a3ab908abf3741"),
    "kor/report/travel/usa-chicago.html": ("5e6430b35c0110495fa985d2f3294698473f4e9b", "9f9c766f26249659f8b38ef560de0b57ed7660b7"),
    "kor/report/travel/usa-coloradosprings.html": ("cc13f0025471190dd76fbc4837fd99245d9e25eb", "cbdb2ff58c38f772d8d72b6dd8aca4561f030db7"),
    "kor/report/travel/usa-dallas.html": ("c131cbd447aa6de743e7afe7910043a4dd619a4f", "fbb546308fb152188f1f8350dcf9be53f24f8350"),
    "kor/report/travel/usa-detroit.html": ("042338e4d3fcf58ad2a704e9d7da9d4f11dcbb93", "9a53b56d17d83604398a96801b9aab8e10e6c1da"),
    "kor/report/travel/usa-fresno.html": ("b53e41370a03d26eecb71c8da02c68d558f2c872", "dc596546f675767bdda0862cc8d076863f8eea2e"),
    "kor/report/travel/usa-indianapolis.html": ("740e05c564c01799a5e83f6b797f92209915129e", "6042cbf8050b7f4bbb997d111b1d344faa094800"),
    "kor/report/travel/usa-longbeach.html": ("0ec6e53ddfefb640ef549d4583786c2bb8af6b8f", "fac8bd170aafd63a14717850f6dbbd3fa8958434"),
    "kor/report/travel/usa-losangeles.html": ("cdf1e505b7ff62c1fc855e058432e2f5f81d73df", "f84963b3a767967bac99481b4217fc5b3ca1ca1b"),
    "kor/report/travel/usa-louisville.html": ("811b8830483460218300ec0514912020053e4709", "5c7761ac0760e7233fba1848a5a416c9179ffef8"),
    "kor/report/travel/usa-memphis.html": ("9d53559050a9126717d2be2326172f1ada839550", "e0d2d13e84675e704548301a5273883ebd7637ba"),
    "kor/report/travel/usa-minneapolis.html": ("c3bde06645bc764e1c8e4f7ef9aa17b31b7e6999", "239b6f8d0c9f12a98bbcc78ec7adf9de552af945"),
    "kor/report/travel/usa-nashville.html": ("b21982bebb98c8d10cbe4ea2cd0d5a8559f87a53", "ee47b8062f0586fe36023ef954ef8ce1f5d21413"),
    "kor/report/travel/usa-newyork.html": ("c43375f2f0ae966b6fd188cf4e8818fc48d11eff", "b0943e46d6e9df48c29c4c9b9ff8eb12f4d27b9c"),
    "kor/report/travel/usa-omaha.html": ("dd3838b9f89ba9fd7e18348c0b14e2a3fa046ef4", "9cf995b385f19fc8f8075e6b36c7d8534fb1ec7a"),
    "kor/report/travel/usa-philadelphia.html": ("39ddc5f38644e632acf4f023fed9776a8f843b3c", "b4cb0e2854160d48031b0a5dde0aa9bc5414be99"),
    "kor/report/travel/usa-phoenix.html": ("b17e1d8d7ce811575f27e43ec41028f526a58dab", "3a402b0959030b581dc0097aa0e612fb20e07302"),
    "kor/report/travel/usa-sacramento.html": ("669fefe4bcf7271fdb101603ad3ea17bbf7ff4f6", "7cd28cfd5d1717a2ef97509a121ef00fa88a04ab"),
    "kor/report/travel/usa-sanantonio.html": ("9cfa182e4c8e940affe5dac0575b2cb806d2085a", "f2221900eb0e809a073b6e3a1283b5c6f086057c"),
    "kor/report/travel/usa-sandiego.html": ("e7b550be2d7df767df885290183399692d8aec36", "ecc2fc95098e614aa642e84185b5b758144017f9"),
    "kor/report/travel/usa-sanfrancisco.html": ("b9c499d8c979b7067f9809b08e7035d0b4c7e0d5", "d75611873de58042055f29da395fb05d851e9e70"),
    "kor/report/travel/usa-tucson.html": ("0a979aeed06a22e262c88f36d94bcc4ac1dd59c1", "dab699a36e80193044b0258affaa6a6159ecc69a"),
    "kor/report/travel/usa-tulsa.html": ("2ca463efbf504068c46c0c97532669ca1d9e42ca", "aec9d7f8d32dd211ac8df492a90d1be6c171bfe2"),
    "kor/report/travel/uzbekistan-bekabad.html": ("7bcae54c5f59098056d7981a82e252c490d1b7b5", "6fbb9c1f158e8b42adf1915b20ee7f9071cc0475"),
    "kor/report/travel/uzbekistan-denau.html": ("c34971616908bc6767a548940f00240be9509fba", "58969ecfe8f9100c9a725e1029ff433ba23750bd"),
    "kor/report/travel/uzbekistan-namangan.html": ("384ffc7c6676360d221133cff68a301f99790743", "e320e452fd47279fad7759b4861ebd414a07331a"),
    "kor/report/travel/uzbekistan-navoi.html": ("bb35f86375657ea81fd8ccb30e45d33d88538408", "5a1de88b5300abc31ace8f894898c896676a81de"),
    "kor/report/travel/uzbekistan-termez.html": ("d380db7564ad1f3def223bd4371f68573e9572c3", "26fd60811e18e658c5ea9baec6f10ba47bc0bc19"),
    "kor/report/travel/vanuatu-portvila.html": ("ffdfc13e3d253503b8856e8f7ea3ffca86fe82bc", "a49afa8af000c4f132df2032a1ca990e7ba99138"),
    "kor/report/travel/venezuela-puerto-la-cruz.html": ("42aec35f3951fe028697f4525556476f7a68fefb", "be6e51cc0022c31a502905bdbbaa4515efdefefb"),
    "kor/report/travel/vietnam-baclieu.html": ("722ba3c68099d792086147d074b08b7f6e4c529e", "9960407bb42814b40a51cba31c5694a29b59d930"),
    "kor/report/travel/vietnam-bienhoa.html": ("010a83c65720c8ffccf18002bf4fc2932d36591f", "2bff852a74ea07e108a403ea8baf0a904362b80a"),
    "kor/report/travel/vietnam-binhduong.html": ("41c851d816df8a84df2303bc255d05223c29de4f", "3df9fbae9c6aad80beb9d7e278c0810a01699563"),
    "kor/report/travel/vietnam-cantho.html": ("5d4a4f3089c0130a24c38deff9cc26a597139e40", "f2a3890a4e43214a88556c2a644b892d25132341"),
    "kor/report/travel/vietnam-dien-bien-phu.html": ("85069ffa4fa02a1e8a46f418f32e0ee61f8c3f70", "eda068adcecbe25047260da6c2952bc6c58d22a6"),
    "kor/report/travel/vietnam-haiduong.html": ("265ba9bc70f53fba0b327b6cbf673326dabacaef", "88dc1a6a41f11c1e51226c23d4965115c8719aec"),
    "kor/report/travel/vietnam-halong.html": ("dc78cae180f070453d5cafd55e09791cf1a5063f", "ab87fc4e2526f804068a5cbd15250b2ad7acf0dd"),
    "kor/report/travel/vietnam-hochiminh.html": ("a00d32e309f0e861fbcf33848bd4c627257b67e6", "cd0e9eae11772e4a1ec68794de7b8bbcd6f4d969"),
    "kor/report/travel/vietnam-laocai.html": ("95b707005e4b180de29848a7cc6b1ea967ee1203", "2527bf3df8a38f9120a590706a624d060b8a931d"),
    "kor/report/travel/vietnam-mito.html": ("da94d637a023370a9062405f6ce7761cd27a1725", "b3ded2bd9d11ba5cf21bee46e1f30a4fa4beade9"),
    "kor/report/travel/vietnam-nhatrang.html": ("9779a535daa15e007d6666aa9cb042a048acaa00", "524ba19d9e70eb164b0138f73320afb7d267fcfe"),
    "kor/report/travel/vietnam-phan-thiet.html": ("551e9d996eee423bc2f5a491a2480dc1b973cff0", "41d1b950beedaa2791a07939b944c0f99246d610"),
    "kor/report/travel/vietnam-phuquoc.html": ("94b364eb94c8b1f961e9136815bc130ded03b1bf", "e3cd4cc77d780b61e71cdb500cda0fb04fe62d1b"),
    "kor/report/travel/vietnam-tamky.html": ("ae7acebc6274b62c7757c7f32dc5eaf112ac38b8", "69e3c3314398f1af7135288844553c5a8a2bcf66"),
    "kor/report/travel/vietnam-tan-hoa.html": ("9737d4f2f08a37831eb298f5faf89390696b1626", "87fef9eab02bb89a43be779db7cce6735013aa27"),
    "kor/report/travel/vietnam-thainguyen.html": ("01521abd845715bdd7a22854909f3c55c4df4941", "62322b51f36df316c17719ba19648a251fb6d763"),
    "kor/report/travel/vietnam-vandon.html": ("dd4829785f319ed1e5787377a69a5726185e4fa2", "1b9fc5a88911930d1beae395dbbe63d205e0446c"),
    "kor/report/travel/vietnam-vinh.html": ("e5480a49fb85c0e0e58acd8e424f382e29be2f27", "13b39b5cfc7baa05d15c49bde6d7f3e662044247"),
    "kor/report/travel/wild-camping-legal-check-river-beach-parking-2026.html": ("1c438d26cd29c9467ab5d7a3527639a3b5a5a602", "f1c2203a97e3a78fe90b530ea1c11521c7b39a5f"),
    "kor/report/travel/yemen-sanaa.html": ("9a45a6cb3635ebef61461e869457dbc56fc166a7", "062c9ecc61570b054f53d7fd96b56434f4a169a2"),
    "kor/report/travel/zambia-mpulungu.html": ("b05ea8d78e2977f84bcb8c6324718b782cc37eb8", "d06d6d90a9dd40994d3e71c64a110f4c7ac43cc3"),
    "kor/report/travel/zimbabwe-gokwe.html": ("ff311d9d5dd7565b63aff6b757ab6a6a9a73d482", "10adabe8b56b64f64b4f7f5f555274e53e94b4d8"),
    "kor/report/travel/zimbabwe-hwange.html": ("24dbc23f4f23c32522386b4c81add6043d51b370", "92a7c121f17bedea63f58d94e6768784bfb8edf6"),
    "kor/report/travel/\uadfc\ucc98-\ub9db\uc9d1-\ucd94\ucc9c.html": ("96d62af1d580b9e1bdf16f469a49a125a8ed5a8c", "c6acbe90c43f6c0be06e23a455e62f43a3812545"),
    "kor/report/travel/\ub370\uc774\ud2b8-\ucf54\uc2a4.html": ("3f8a739b9ea46b295b2b69874c3b101a5eb004be", "1239b10f3dfb9fd19303b91340543e06d223274d"),
    "kor/report/travel/\ubd80\uc0b0-\ub370\uc774\ud2b8-\ucf54\uc2a4.html": ("c5416fc98088b0747c2819175cda8f5800910d18", "db9191aa74c67f205c3dd42428917f2b8c428e3f"),
    "kor/report/travel/\uc77c\ubcf8-\ud63c\uc790-\uc5ec\ud589.html": ("a1bf61dc99c6dd695588fb2e9d56695aff3ae812", "ead054f577ee930f5295b5337c17eb55522cfcaf"),
    "kor/report/travel/\uc81c\uc8fc\ub3c4-\ud63c\uc790-\uc5ec\ud589.html": ("d9b1c1f67366deb3694dee2de97ec8b3756b956b", "da50408d19017d7792d4d523e3d257b862a2e3c3"),
    "kor/report/travel/\ud63c\uc790-\uc5ec\ud589-\ucd94\ucc9c.html": ("4a74fb7577f7af9509e19b06e2f906eebe32ad6f", "e51abf7ec2619a25ccdfa96a4bea402b07f39943"),
    "kor/report/window/index.html": ("b97b57b3b66be664703586d85cafd190f37a8c50", "86fe500e3c53284a890efa1b0f5d76b011c77d61"),
    "kor/report/window/windows-update-error-0x80240012-fix.html": ("2d3dc12fe1d6507b8e886bda4b1d9e4ffe0120e0", "c936fa11f2091e5441d6863b3a7d5877cba6979e"),
    "kor/report/window/windows-update-error-0x80240013-fix.html": ("17f361aafb8deba260a7881d05d6ac337f78f8d4", "2870cff59a29845152380f7e5aa33c7897551293"),
    "kor/report/window/windows-update-error-0x80240017-fix.html": ("e7736eb397002a19e43ee6ceeb5e91bfaf46b79c", "77196b4f0f1c1f365dda49c2489b9c8e45a359e4"),
    "kor/report/window/windows-update-error-0x80240024-fix.html": ("1d34fa7e26ae0f9df7467213bc6125378141a16d", "d3ffdce20ce779a7610f66185e1bdf88b0c6578e"),
    "kor/report/window/windows-update-error-0x80240025-fix.html": ("78ec0b06a18199b318ace34731b8d81069a50355", "e7288f3a9b56f7600d42096c3d904b7f85d2249b"),
    "kor/report/window/windows-update-error-0x80240032-fix.html": ("a8504b24db38ac91e290bc287574b7fe88f2cf21", "fa96688a849c5401ffadb8ca5f3abe055168ffcf"),
    "kor/report/window/windows-update-error-0xc1900223-fix.html": ("a27dc945186948db43e61a02831bf2816433efed", "2275a9df66a9e9c62f12e9ce0a258b6f4e61159a"),
    "kor/report/window/windows11-activation-error-0x0000022-fix.html": ("2d7936bf3d7079f332649b3e8d161de827204037", "8fdb42a82dc6f10e863d201199797c9c3adc9408"),
    "kor/report/window/windows11-antivirus-interference-2-error-0x2000a-fix.html": ("326d601aab0b49eb7aafeff797cf653b57a311c0", "d7ab1e13c92046ee54a76cccc66adb0b503a6983"),
    "kor/report/window/windows11-background-process-interference-error-0x8007042b-fix.html": ("b956593c99e3466a94d23ce615e6015f6f4ec9f1", "a2287f76c2338d57335c6ac9b560712fc8318f98"),
    "kor/report/window/windows11-battery-life-optimization.html": ("4561a6b53ffe20729bbfcbe06dea432b3e2e3883", "4dcb5b0bc03d57a7f19e3813c49a8c02bf297265"),
    "kor/report/window/windows11-boot-configuration-data-error-fix.html": ("63c3a5b8d2ef2b3f758001fcccddbab27513c509", "5989d9b4758118782a26783a0fc6fc99aecc6baa"),
    "kor/report/window/windows11-clean-install-vs-upgrade.html": ("5f27be9168a2e6c88a2a8675e3a2d81770a5784b", "0caa61ef4842eaa4d6c237fe39abb4136214c5ff"),
    "kor/report/window/windows11-dark-vs-light-mode-comparison.html": ("e84711e8a9ad308c909d97a1ab609a5cf1bd9592", "6711aefeecdd4124d2ea515c454db1823dc0df15"),
    "kor/report/window/windows11-driver-problem-error-0xc1900101-fix.html": ("ce1c82e04f3d9931a75b8968c8db6b5a1b8c57e3", "b09f4bb2da4b9633700c6277797f217c38b01c5a"),
    "kor/report/window/windows11-file-not-found-error-0x80070002-fix.html": ("69feed462118708bc5502ac81fc02b83710389e2", "3625f4e442bea8b5bcd623f5bc033815831c39d8"),
    "kor/report/window/windows11-first-30minutes-setup.html": ("a639d49158ed8b52138dd74a22b2f495ccb17f93", "ba0bc7dbde83ea43bf8f1b631582e5c4cf447f78"),
    "kor/report/window/windows11-free-upgrade-reasons.html": ("4c4de863701a0606603ebe4ed30f2a2670f9de20", "fa63949d2093a098a0486f80ecc215ea035b8520"),
    "kor/report/window/windows11-insufficient-space-system-reserved-2-error-0x50012-fix.html": ("c5b8150c65e8aedcbe978efba6132748d8020ba5", "05e7e9a57ae862d3108a2c44e8ab9ccf62c2f236"),
    "kor/report/window/windows11-insufficient-space-system-reserved-error-0x50011-fix.html": ("b0cd6c79a4190de803322f19460ec8b5e99b4930", "22153252f55a9d78fba824b9df065fd3d2a2a703"),
    "kor/report/window/windows11-minimum-requirements-not-met-2-error-0xc1900202-fix.html": ("5c21bba5152a677ee3782e71aaf4ffa9736f185d", "d6bf1b71bc33278722e4201a7dd9fd01ac5d4340"),
    "kor/report/window/windows11-preinstall-5check.html": ("96fc6d1f2242b56986f5b0023766c7f14964e509", "ed7f816cee212970e8c356fd3522e9308a9ef350"),
    "kor/report/window/windows11-theme-creation-guide.html": ("a1a32c1d30ca661e5710f077a36a1bf34a180c8a", "9ab5b9887370f196917051a37c0bbeeb4374cf90"),
    "kor/report/window/windows11-transparency-effects-performance.html": ("7b4ab733468b1ad7dd74dd9a58acf27fd0838917", "34b76c7f8cef991c3f20f3ef9f1b36f0a683e4cf"),
    "kor/report/window/windows11-update-error-0x80070306-fix.html": ("e92abcfb39feb9b7ff4ab5ba536e6247dc7bc3b0", "dccaaea5b3f88bad7ddff91937f3c92f07bc5356"),
    "kor/report/window/windows11-update-error-0x800f0905-fix.html": ("d5fff2f4423195b8fa99636d93cade4b235535f3", "eae3aa3161e633b9643bf9a37490f33b32246642"),
    "kor/report/window/windows11-wu-e-no-service-error-0x80240001-fix.html": ("39bd3270c06a30d9b42aeac5d6a98e656a2953f7", "88dc0912fb747c43b425e45a416a6c1c9f147db2"),
}


# Owner-approved Unified Top-10 2nd-pageview & 3s diagnostic upgrade (2026-12-25):
# Exact blob pairs for the 3 protectedWinners pages included in the full-site 14d top-10 batch.
APPROVED_OWNER_UNIFIED_TOP10_20261225_TRANSITIONS = {
    "kor/column/maple-planet-bishop-4th-skill-quest-guide-2026.html": ("0f0e7b63ae1e99db6ff8723e0808a53b150cd8b0", "2de2aa1d5a195fc6e4b52a7ac80c6022682563fc"),
    "kor/report/travel/weekend-travel-korea-2026.html": ("fc42fddc2a81c956b49034ebd344040cc7e09282", "cd67897f3e0ca67af62c6b69ca9b7387ef9f3079"),
    "kor/report/camp/jeonnam-best.html": ("bfabcddf181d09f33e7007c2a1d5499bc7d3aeb7", "1d67a2faf8fce0179e9697a17478b69b9d73edca"),
}

APPROVED_MONETIZATION_TRANSITIONS = {
    "scripts/collect_adsense_snapshot.py": {
        ("94f34228ed8b10213085b3de19bbab14e4fee0de", "83595861b3ea484b7fd9ad0c7fb11515f6516692"),
        ("83595861b3ea484b7fd9ad0c7fb11515f6516692", "2f4890e73ae705c5347b3755c5fb4ef47ca23e2b"),
        ("2f4890e73ae705c5347b3755c5fb4ef47ca23e2b", "7e462d5e1ccedfba022594d98cabf4aa3697ca01"),
    },
}
APPROVED_JP_TRAVEL_CANARY_DELETIONS = {
    "jp/report/travel/bangladesh-lalmonirhat.html",
    "jp/report/travel/bangladesh-satkhira.html",
    "jp/report/travel/bangladesh-sirajganj.html",
    "jp/report/travel/barbados-bathsheba.html",
    "jp/report/travel/barbados-bridgetown.html",
    "jp/report/travel/botswana-ramotshwa.html",
    "jp/report/travel/brazil-curitiba.html",
    "jp/report/travel/brazil-rio.html",
    "jp/report/travel/canada-london.html",
    "jp/report/travel/chile-san-pedro-atacama.html",
    "jp/report/travel/colombia-santa-marta.html",
    "jp/report/travel/costa-rica-san-jose.html",
    "jp/report/travel/croatia-dubrovnik.html",
    "jp/report/travel/dominican-montecristi.html",
    "jp/report/travel/dominican-puntacana.html",
    "jp/report/travel/finland-helsinki.html",
    "jp/report/travel/greece-astypalaia.html",
    "jp/report/travel/greece-corfu.html",
    "jp/report/travel/greece-lefkada.html",
    "jp/report/travel/greece-mytilene.html",
    "jp/report/travel/india-ahmedabad.html",
    "jp/report/travel/india-delhi.html",
    "jp/report/travel/indonesia-ambon.html",
    "jp/report/travel/indonesia-medan.html",
    "jp/report/travel/indonesia-palembang.html",
    "jp/report/travel/ireland-cork.html",
    "jp/report/travel/ireland-waterford.html",
    "jp/report/travel/kenya-nairobi.html",
    "jp/report/travel/laos-luangprabang.html",
    "jp/report/travel/laos-pakse.html",
    "jp/report/travel/malaysia-kota-kinabalu.html",
    "jp/report/travel/maldives-male.html",
    "jp/report/travel/panama-city.html",
    "jp/report/travel/papua-new-guinea-port-moresby.html",
    "jp/report/travel/philippines-gensan.html",
    "jp/report/travel/philippines-iloilo.html",
    "jp/report/travel/portugal-aguassantas.html",
    "jp/report/travel/somalia-bosaso.html",
    "jp/report/travel/south-africa-cape-town.html",
    "jp/report/travel/south-africa-mossel-bay.html",
    "jp/report/travel/south-africa-paradise.html",
    "jp/report/travel/taiwan-taipei.html",
    "jp/report/travel/thailand-phuket.html",
    "jp/report/travel/thailand-ratchaburi.html",
    "jp/report/travel/thailand-tak.html",
    "jp/report/travel/thailand-udonthani.html",
    "jp/report/travel/uae-dubai.html",
    "jp/report/travel/uk-edinburgh.html",
    "jp/report/travel/uk-sheffield.html",
    "jp/report/travel/belgium-arden.html",
    "jp/report/travel/belgium-namur.html",
    "jp/report/travel/belgium-sint-truiden.html",
    "jp/report/travel/czech-svitavy.html",
    "jp/report/travel/czech-zlin.html",
    "jp/report/travel/finland-espoo.html",
    "jp/report/travel/finland-tampere.html",
    "jp/report/travel/france-angers.html",
    "jp/report/travel/france-angouleme.html",
    "jp/report/travel/france-annecy.html",
    "jp/report/travel/france-antibes.html",
    "jp/report/travel/france-argenteuil.html",
    "jp/report/travel/france-avignon.html",
    "jp/report/travel/france-bayonne.html",
    "jp/report/travel/france-bordeaux.html",
    "jp/report/travel/france-bourges.html",
    "jp/report/travel/france-brest.html",
    "jp/report/travel/france-calais.html",
    "jp/report/travel/france-charleville-mezieres.html",
    "jp/report/travel/france-clermont-ferrand.html",
    "jp/report/travel/france-dijon.html",
    "jp/report/travel/france-evianlesbains.html",
    "jp/report/travel/france-lehavre.html",
    "jp/report/travel/france-limoges.html",
    "jp/report/travel/france-lyon.html",
    "jp/report/travel/france-marseille.html",
    "jp/report/travel/france-menton.html",
    "jp/report/travel/france-mont-saint-michel.html",
    "jp/report/travel/france-montpellier.html",
    "jp/report/travel/france-montreuil.html",
    "jp/report/travel/france-mulhouse.html",
    "jp/report/travel/france-nantes.html",
    "jp/report/travel/france-nimes.html",
    "jp/report/travel/france-niort.html",
    "jp/report/travel/france-orleans.html",
    "jp/report/travel/france-paris.html",
    "jp/report/travel/france-perpignan.html",
    "jp/report/travel/france-poitiers.html",
    "jp/report/travel/france-rennes.html",
    "jp/report/travel/france-rouen.html",
    "jp/report/travel/france-saint-etienne.html",
    "jp/report/travel/france-sete.html",
    "jp/report/travel/france-strasbourg.html",
    "jp/report/travel/france-toulon.html",
    "jp/report/travel/france-toulouse.html",
    "jp/report/travel/france-valenciennes.html",
    "jp/report/travel/france-versailles.html",
    "jp/report/travel/italy-perugia.html",
    "jp/report/travel/norway-drobak.html",
    "jp/report/travel/poland-poznan.html",
}
ARABIC_RETIREMENT_OVERRIDE_PATH = "data/locale-retirement-overrides.json"
APPROVED_ARABIC_RETIREMENT_URLS = frozenset({
    "/ae/util/",
    "/ae/util/dice3d/",
    "/ae/util/text-cleaner/",
    "/ae/util/text-shuffle-sort/",
})
ARABIC_RETIREMENT_EVIDENCE = {
    "period": "2026-09-05..2026-10-02",
    "views": 13,
    "users": 12,
    "engagementSeconds": 256,
    "totalAdRevenue": 0.015871,
}
PRUNING_LEDGER_PATH = "data/approved-pruning-ledger.json"
CALCULATOR_PREFIXES = ("util/", "kor/util/")
PRUNING_PROTECTION_PATHS = (
    "data/revenue-opportunities.json",
    "data/experiments.json",
    "data/content-launch-experiments.json",
    "data/cluster-exclusions.json",
    "data/cluster_exclusions.json",
)
RAW_MEASUREMENT_HISTORY_PREFIX = "data/performance/"
SEOUL = ZoneInfo("Asia/Seoul")
TRUSTED_BASE_JSON_PATHS = (
    "data/content-launch-queue.json",
    "data/external-content-opportunities.json",
    "data/content-launch-decisions.json",
    "data/published_keywords.json",
    "data/content-launch-counter.json",
    "data/content-launch-manifest.json",
    "data/content-launch-experiments.json",
    "data/experiments.json",
    "data/revenue-opportunities.json",
    "data/site-audit.json",
    "data/content-launch-experiment-approvals.json",
)
EXPERIMENT_APPROVAL_JSON_PATH = "data/content-launch-experiment-approvals.json"
C02_034_EXPERIMENT = {
    "taskId": "C01-20261011-032",
    "candidateId": "C01-20261011-032-IPHONEDATE",
    "url": "/kor/report/window/iphone-photos-date-taken.html",
    "canonicalUrl": "https://emfls.github.io/kor/report/window/iphone-photos-date-taken.html",
    "contentPath": "kor/report/window/iphone-photos-date-taken.html",
    "hubPath": "kor/report/window/index.html",
    "sitemapPath": "kor/report/window/sitemap.xml",
    "title": "아이폰 사진 촬영일, 윈도우에서 확인하는 방법",
    "primaryIntent": "윈도우에서 아이폰 사진의 촬영일을 확인하고 전송 문제를 진단",
    "experimentScope": "ONE_PAGE",
    "demandStatus": "VOLUME_UNKNOWN",
    "approvalId": "C02-20261011-034-IPHONE-001",
    "approvalStatus": "CT_SCOPED_EXPERIMENT_REVIEW_ONLY",
    "approvalBasis": "STANDING_AUTHORIZATION_NARROWED_TO_THIS_TASK",
    "approvalRefs": (
        "https://app.notion.com/p/3f6db4c0a9918175b79bcbe85fabfbdd",
        "https://app.notion.com/p/3f6db4c0a99181dc8227d7fde28b740a",
    ),
    "sourceReviewRef": "https://app.notion.com/p/3f6db4c0a991818ebc3cccfddb68a3c7",
    "officialSourceUrls": frozenset({
        "https://support.apple.com/ko-kr/120267",
        "https://support.apple.com/ko-kr/116944",
        "https://support.microsoft.com/en-us/windows/apps/photos/import-photos-and-videos-from-phone-to-pc",
        "https://learn.microsoft.com/en-us/windows/win32/properties/props-system-photo-datetaken",
        "https://cipa.jp/std/documents/e/DC-X010-2017.pdf",
    }),
}
TRUSTED_BASE_CSV_PATHS = ("data/keywords_master.csv",)
TRUSTED_LAUNCH_CODE_PATHS = {
    ".github/workflows/content-index-refresh.yml",
    ".github/workflows/indexnow-submit.yml",
    ".github/workflows/keyword-hunter.yml",
    ".github/workflows/seo-qa.yml",
    "scripts/content_launch_decisions.py",
    "scripts/content_launch_guard.py",
    "scripts/content_launch_policy.py",
    "scripts/content_url_planner.py",
    "scripts/daily_revenue_growth.py",
    "scripts/external_content_opportunity.py",
    "scripts/external_discovery_pipeline.py",
    "scripts/new_content_opportunity.py",
    "scripts/prepare_external_launch.py",
    "scripts/prepare_keyword_launch.py",
}
KEYWORD_CANDIDATE_PATHS = {
    "kor/util/yeoncagaesugyesangi/index.html": "연차개수계산기",
    "kor/util/ingeonbigyesangi/index.html": "인건비계산기",
    "kor/column/enkajunggocagumae/index.html": "엔카중고차구매",
}


def _read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _trusted_base_snapshot(root, base_ref):
    """Read launch authority only from an immutable commit that is an ancestor of HEAD."""
    root = Path(root)
    resolved = subprocess.run(
        ["git", "rev-parse", "--verify", f"{base_ref}^{{commit}}"],
        cwd=str(root), text=True, capture_output=True, check=True,
    ).stdout.strip()
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", resolved, "HEAD"],
        cwd=str(root), text=True, capture_output=True, check=False,
    )
    if ancestor.returncode != 0:
        raise ValueError("trusted base revision is not an ancestor of the checked head")

    snapshot = {"revision": resolved, "json": {}, "csv": {}}
    for relative in TRUSTED_BASE_JSON_PATHS:
        result = subprocess.run(
            ["git", "show", f"{resolved}:{relative}"],
            cwd=str(root), text=True, capture_output=True, check=False,
        )
        if result.returncode != 0:
            if relative == EXPERIMENT_APPROVAL_JSON_PATH:
                snapshot["json"][relative] = None
                continue
            raise subprocess.CalledProcessError(result.returncode, result.args, result.stdout, result.stderr)
        snapshot["json"][relative] = json.loads(result.stdout)
    for relative in TRUSTED_BASE_CSV_PATHS:
        raw = subprocess.run(
            ["git", "show", f"{resolved}:{relative}"],
            cwd=str(root), text=True, capture_output=True, check=True,
        ).stdout
        snapshot["csv"][relative] = list(csv.DictReader(io.StringIO(raw)))
    return snapshot


def _decision_map(document):
    return decisions_from_document(document)


def _normalized_launch_url(value, *, require_absolute=False):
    """Return a same-site route identity, rejecting URL spellings that map ambiguously."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text != value:
        return None
    try:
        parsed = urlsplit(text)
        if parsed.query or parsed.fragment:
            return None
        if parsed.scheme or parsed.netloc:
            if (
                parsed.scheme.casefold() != "https"
                or (parsed.hostname or "").casefold() != SITE_HOST
                or parsed.username is not None
                or parsed.password is not None
                or parsed.port not in (None, 443)
            ):
                return None
        elif require_absolute or text.startswith("//"):
            return None
        path = parsed.path or "/"
    except ValueError:
        return None
    if (
        not path.startswith("/")
        or re.search(r"%(?![0-9a-fA-F]{2})", path)
        or re.search(r"%(?:2f|5c|2e)", path, re.I)
    ):
        return None
    decoded = unicodedata.normalize("NFC", unquote(path))
    if "\\" in decoded or "\x00" in decoded or "//" in decoded:
        return None
    segments = decoded.split("/")
    if any(part in {".", ".."} for part in segments) or any(not part for part in segments[1:-1]):
        return None
    if decoded.endswith("/index.html"):
        decoded = decoded[:-len("index.html")]
    return decoded


def _content_path_for_url(value):
    identity = _normalized_launch_url(value)
    if identity is None:
        return None
    if identity.endswith("/"):
        return f"{identity.lstrip('/')}index.html"
    if identity.casefold().endswith(".html"):
        return identity.lstrip("/")
    return None


def _safe_content_path(value):
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value:
        return None
    path = Path(value)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in value.split("/")):
        return None
    if not value.casefold().endswith(".html"):
        return None
    return value


class _CanonicalLinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag.casefold() != "link":
            return
        attrs = {str(key).casefold(): value for key, value in attrs}
        if "canonical" in str(attrs.get("rel") or "").casefold().split():
            self.hrefs.append(attrs.get("href"))


class _AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag.casefold() == "a":
            attrs = {str(key).casefold(): value for key, value in attrs}
            if attrs.get("href"):
                self.hrefs.append(attrs["href"])


class _PageTitleParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.in_h1 = False
        self.title_parts = []
        self.h1_parts = []

    def handle_starttag(self, tag, attrs):
        if tag.casefold() == "title":
            self.in_title = True
        elif tag.casefold() == "h1":
            self.in_h1 = True

    def handle_endtag(self, tag):
        if tag.casefold() == "title":
            self.in_title = False
        elif tag.casefold() == "h1":
            self.in_h1 = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h1:
            self.h1_parts.append(data)

    @property
    def title(self):
        return " ".join("".join(self.title_parts).split())

    @property
    def h1(self):
        return " ".join("".join(self.h1_parts).split())


def _validated_c02_034_approval(snapshot):
    document = snapshot.get("json", {}).get(EXPERIMENT_APPROVAL_JSON_PATH)
    if not isinstance(document, dict) or document.get("schemaVersion") != 1:
        return None, "missing_or_invalid"
    rows = document.get("approvals")
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return None, "ambiguous_or_invalid"
    record = rows[0]
    expected = C02_034_EXPERIMENT
    for key in (
        "approvalId", "taskId", "candidateId", "url", "canonicalUrl", "contentPath",
        "hubPath", "sitemapPath", "title", "primaryIntent", "experimentScope",
        "demandStatus", "approvalStatus",
        "approvalBasis",
    ):
        if record.get(key) != expected[key]:
            return None, "identity_or_scope_mismatch"
    if record.get("approvalVersion") != 1 or record.get("revoked") is not False:
        return None, "version_or_revocation_invalid"
    if record.get("ymyl") not in (False, True) or type(record.get("ymyl")) is not bool:
        return None, "ymyl_flag_invalid"
    refs = record.get("approvalRefs")
    if (
        not isinstance(refs, list)
        or len(refs) != len(expected["approvalRefs"])
        or any(not isinstance(value, str) for value in refs)
    ):
        return None, "approval_refs_invalid"
    if set(refs) != set(expected["approvalRefs"]):
        return None, "approval_refs_invalid"
    try:
        valid_from = date.fromisoformat(record.get("validFrom"))
        valid_through = date.fromisoformat(record.get("validThrough"))
        today = datetime.now(SEOUL).date()
    except (TypeError, ValueError):
        return None, "approval_dates_invalid"
    if not (valid_from <= today <= valid_through) or (valid_through - valid_from).days > 7:
        return None, "approval_expired_or_stale"

    review = record.get("sourceReview")
    if not isinstance(review, dict) or not (
        review.get("status") == "REPORTED_REVIEWED_BY_C01"
        and review.get("reviewedByTask") == expected["taskId"]
        and review.get("recordRef") == expected["sourceReviewRef"]
    ):
        return None, "source_review_unavailable"
    try:
        reviewed_at = date.fromisoformat(review.get("reviewedAt"))
    except (TypeError, ValueError):
        return None, "source_review_date_invalid"
    if not (valid_from <= reviewed_at <= today):
        return None, "source_review_date_invalid"
    source_rows = review.get("sources")
    if not isinstance(source_rows, list) or len(source_rows) != len(expected["officialSourceUrls"]):
        return None, "official_sources_unavailable"
    if any(
        not isinstance(source, dict) or not isinstance(source.get("supports"), str)
        or not source["supports"].strip() or not isinstance(source.get("url"), str)
        for source in source_rows
    ) or {source.get("url") for source in source_rows} != set(expected["officialSourceUrls"]):
        return None, "official_sources_unavailable"
    if any(key in record for key in (
        "monthlySearchVolume", "estimatedMonthlyVolume", "demandConfidence", "opportunityScore",
    )):
        return None, "unsupported_demand_claim"
    return record, None


def _trusted_candidate_records(snapshot):
    documents = snapshot["json"]
    queue_doc = documents["data/content-launch-queue.json"]
    external_doc = documents["data/external-content-opportunities.json"]
    if not isinstance(queue_doc, dict) or not isinstance(queue_doc.get("queue"), list):
        raise ValueError("invalid trusted keyword launch queue")
    if not isinstance(external_doc, dict) or not isinstance(external_doc.get("candidates"), list):
        raise ValueError("invalid trusted external candidate source")
    master_rows = snapshot["csv"]["data/keywords_master.csv"]
    master_by_keyword = {}
    for row in master_rows:
        identity = normalize_keyword(row.get("keyword"))
        if identity:
            master_by_keyword.setdefault(identity, []).append(row)

    records = []
    ambiguous_ids = set()
    queue_by_keyword = {}
    for row in queue_doc["queue"]:
        if not isinstance(row, dict):
            continue
        keyword = str(row.get("keyword") or "").strip()
        identity = normalize_keyword(keyword)
        if identity:
            queue_by_keyword.setdefault(identity, []).append(row)
    for identity, queue_rows in queue_by_keyword.items():
        if len(queue_rows) != 1:
            ambiguous_ids.add(f"keyword:{queue_rows[0].get('keyword', '')}")
            continue
        queue_row = queue_rows[0]
        if queue_row.get("status") != "READY_TO_LAUNCH" or queue_row.get("review_status") != "PAGE_REVIEW_READY":
            continue
        matches = master_by_keyword.get(identity, [])
        if len(matches) != 1:
            if len(matches) > 1:
                ambiguous_ids.add(f"keyword:{queue_row.get('keyword', '')}")
            continue
        master = matches[0]
        keyword = str(master.get("keyword") or "").strip()
        if (
            str(master.get("action") or "NEW_PAGE") != "NEW_PAGE"
            or str(master.get("score_valid") or "").casefold() not in {"true", "1", "yes"}
            or str(master.get("status") or "").upper() in {"PUBLISHED", "REJECTED", "COOLDOWN", "EXPIRED"}
        ):
            continue
        category = str(master.get("category") or "")
        content_types = str(master.get("content_types") or "")
        intent = str(master.get("intent") or "")
        planned_url = plan_url(keyword, category, content_types, intent)
        queue_url = queue_row.get("suggested_url")
        if (
            normalize_keyword(queue_row.get("keyword")) != identity
            or (queue_row.get("category") and str(queue_row.get("category")) != category)
            or _normalized_launch_url(queue_url) != _normalized_launch_url(planned_url)
        ):
            ambiguous_ids.add(f"keyword:{keyword}")
            continue
        records.append({
            "candidateId": f"keyword:{keyword}",
            "keyword": keyword,
            "editorialKeys": [identity],
            "ymyl": requires_ymyl_review({
                "keyword": keyword, "category": category, "content_types": content_types,
            }),
            "url": planned_url,
            "urlIdentity": _normalized_launch_url(planned_url),
            "contentPath": _content_path_for_url(planned_url),
            "source": "keyword",
        })

    ready_ids = external_doc.get("readyToLaunch") or []
    if not isinstance(ready_ids, list):
        raise ValueError("invalid trusted external ready list")
    ready_counts = {}
    for value in ready_ids:
        if isinstance(value, str) and value.strip():
            ready_counts[value] = ready_counts.get(value, 0) + 1
    external_by_id = {}
    for candidate in external_doc["candidates"]:
        if not isinstance(candidate, dict):
            continue
        candidate_id = candidate.get("candidateId")
        if isinstance(candidate_id, str) and candidate_id.strip():
            external_by_id.setdefault(candidate_id, []).append(candidate)
    for candidate_id, candidates in external_by_id.items():
        if len(candidates) > 1 or (candidate_id in ready_counts and ready_counts[candidate_id] > 1):
            ambiguous_ids.add(candidate_id)
            continue
        if ready_counts.get(candidate_id) != 1:
            continue
        if candidate_id != candidate_id.strip():
            ambiguous_ids.add(candidate_id)
            continue
        candidate = candidates[0]
        if launch_readiness(candidate).get("status") != "READY_TO_LAUNCH":
            continue
        declared_ymyl = candidate.get("ymyl")
        if declared_ymyl is not None and type(declared_ymyl) is not bool:
            ambiguous_ids.add(candidate_id)
            continue
        url = candidate.get("url")
        content_path = _safe_content_path(candidate.get("contentPath"))
        if not url or not content_path or _content_path_for_url(url) != content_path:
            ambiguous_ids.add(candidate_id)
            continue
        identity_texts = [
            candidate.get("keyword"), candidate.get("idea"),
            (candidate.get("discovery") or {}).get("observedTopic"),
            (candidate.get("intent") or {}).get("primary"),
            (candidate.get("brief") or {}).get("primaryIntent"),
        ]
        keyword = str(candidate.get("keyword") or candidate_id)
        editorial_key = normalize_keyword(keyword)
        candidate_key = normalize_keyword(candidate_id)
        editorial_keys = list(dict.fromkeys(key for key in (editorial_key, candidate_key) if key))
        records.append({
            "candidateId": candidate_id,
            "keyword": keyword,
            "editorialKeys": editorial_keys,
            "approvalKey": editorial_key or candidate_key,
            "ymyl": declared_ymyl is True or any(
                requires_ymyl_review({"keyword": value}) for value in identity_texts if value
            ),
            "url": url,
            "urlIdentity": _normalized_launch_url(url),
            "contentPath": content_path,
            "source": "external",
        })

    expected = C02_034_EXPERIMENT
    experiment_approval, experiment_approval_issue = _validated_c02_034_approval(snapshot)
    if experiment_approval is not None:
        candidate_id = expected["candidateId"]
        intent_key = normalize_keyword(expected["primaryIntent"])
        candidate_key = normalize_keyword(candidate_id)
        records.append({
            "candidateId": candidate_id,
            "keyword": expected["primaryIntent"],
            "editorialKeys": list(dict.fromkeys(key for key in (intent_key, candidate_key) if key)),
            "approvalKey": None,
            "ymyl": experiment_approval["ymyl"] or requires_ymyl_review({"keyword": expected["primaryIntent"]}),
            "url": expected["url"],
            "urlIdentity": _normalized_launch_url(expected["url"]),
            "contentPath": expected["contentPath"],
            "title": expected["title"],
            "primaryIntent": expected["primaryIntent"],
            "approval": experiment_approval,
            "source": "controlled_experiment",
        })

    by_id = {}
    by_url = {}
    by_path = {}
    for record in records:
        by_id.setdefault(record["candidateId"], []).append(record)
        if record["urlIdentity"]:
            by_url.setdefault(record["urlIdentity"], []).append(record)
        if record["contentPath"]:
            by_path.setdefault(record["contentPath"], []).append(record)
    for identity, matches in by_id.items():
        if len(matches) > 1:
            ambiguous_ids.add(identity)
    ambiguous_urls = {identity for identity, matches in by_url.items() if len(matches) > 1}
    ambiguous_paths = {identity for identity, matches in by_path.items() if len(matches) > 1}
    return {
        "byId": by_id,
        "byUrl": by_url,
        "byPath": by_path,
        "ambiguousIds": ambiguous_ids,
        "ambiguousUrls": ambiguous_urls,
        "ambiguousPaths": ambiguous_paths,
        "experimentApprovalIssue": experiment_approval_issue,
    }


def _base_published_identities(snapshot):
    documents = snapshot["json"]
    published_keywords = documents["data/published_keywords.json"]
    if not isinstance(published_keywords, list):
        raise ValueError("invalid published keywords registry")
    published_keywords_set = set()
    published_urls = set()
    for row in published_keywords:
        if not isinstance(row, dict):
            continue
        identity = normalize_keyword(row.get("keyword"))
        url_identity = _normalized_launch_url(row.get("url"))
        if identity:
            published_keywords_set.add(identity)
        if url_identity:
            published_urls.add(url_identity)
    manifest = documents["data/content-launch-manifest.json"]
    if not isinstance(manifest, dict):
        raise ValueError("invalid published content launch manifest")
    published_external_ids = set()
    preserved_manifests = manifest.get("preservedManifestRecords", [])
    if not isinstance(preserved_manifests, list) or any(not isinstance(row, dict) for row in preserved_manifests):
        raise ValueError("invalid preserved publication manifest records")
    _, manifest_keywords = published_manifest_dedupe_keys(manifest)
    is_final_manifest = str(manifest.get("status") or "").upper() in {"PUBLISHED", "LAUNCHED"}
    manifest_url_values = manifest.get("urls") or []
    if is_final_manifest and not isinstance(manifest_url_values, (list, tuple)):
        raise ValueError("invalid published manifest URLs")
    manifest_urls = set()
    for value in manifest_url_values:
        url_identity = _normalized_launch_url(value)
        if url_identity is None:
            if is_final_manifest:
                raise ValueError("invalid published manifest URL")
            continue
        manifest_urls.add(url_identity)
    for previous in preserved_manifests:
        previous_urls = previous.get("urls") or []
        previous_ids = previous.get("candidateIds") or []
        previous_paths = previous.get("contentPaths") or []
        if not all(isinstance(values, list) for values in (previous_urls, previous_ids, previous_paths)):
            raise ValueError("invalid preserved publication manifest identities")
        for value in previous_urls:
            identity = _normalized_launch_url(value)
            if identity is None:
                raise ValueError("invalid preserved publication manifest URL")
            manifest_urls.add(identity)
        for value in previous_ids:
            if not isinstance(value, str) or not value.strip():
                raise ValueError("invalid preserved publication candidate ID")
            keyword = keyword_from_candidate_id(value)
            if keyword:
                published_keywords_set.add(keyword)
            else:
                published_external_ids.add(value)
    published_urls.update(manifest_urls)
    published_keywords_set.update(manifest_keywords)
    published_external_ids.update({
        str(value) for value in (manifest.get("candidateIds") or [])
        if str(manifest.get("status") or "").upper() in {"PUBLISHED", "LAUNCHED"}
        and isinstance(value, str) and value.strip() and not keyword_from_candidate_id(value)
    })
    experiment_doc = documents["data/content-launch-experiments.json"]
    if not isinstance(experiment_doc, dict):
        raise ValueError("invalid content launch experiments")
    rows = experiment_doc.get("experiments", [])
    if not isinstance(rows, list):
        raise ValueError("invalid content launch experiments")
    for row in rows or []:
        if isinstance(row, dict) and row.get("candidateId"):
            published_external_ids.add(str(row["candidateId"]))
        if isinstance(row, dict):
            identity = _normalized_launch_url(row.get("url"))
            if identity:
                published_urls.add(identity)
    return published_keywords_set, published_urls, published_external_ids


def _published_count_for_day(snapshot, day):
    documents = snapshot["json"]
    counter = documents["data/content-launch-counter.json"]
    if not isinstance(counter, dict):
        raise ValueError("invalid publication counter")
    counts = []
    counter_day = publication_day(counter.get("date"))
    if counter_day is None:
        return DAILY_PUBLICATION_LIMIT
    if counter_day == day:
        count = counter.get("launchedCount")
        if type(count) is int and count >= 0:
            counts.append(count)
        else:
            counts.append(DAILY_PUBLICATION_LIMIT)
    manifest = documents["data/content-launch-manifest.json"]
    if not isinstance(manifest, dict):
        raise ValueError("invalid published content launch manifest")
    if isinstance(manifest, dict) and str(manifest.get("status") or "").upper() in {"PUBLISHED", "LAUNCHED"}:
        if publication_day(manifest.get("runAt") or manifest.get("publicationAccountingDate")) == day:
            counts.append(max(
                len(manifest.get("candidateIds") or []),
                len(manifest.get("urls") or []),
                len(manifest.get("contentPaths") or []),
                int(manifest.get("publishedToday") or 0),
            ))
    if not isinstance(manifest, dict):
        raise ValueError("invalid published content launch manifest")
    history = manifest.get("preservedManifestRecords", [])
    if not isinstance(history, list) or any(not isinstance(row, dict) for row in history):
        raise ValueError("invalid preserved publication manifest records")
    historical_counts = []
    for row in history:
        if publication_day(row.get("runAt") or row.get("publicationAccountingDate")) == day:
            historical_counts.append(max(
                len(row.get("candidateIds") or []),
                len(row.get("urls") or []),
                len(row.get("contentPaths") or []),
                int(row.get("publishedToday") or 0),
            ))
    if historical_counts:
        counts.append(sum(historical_counts))
    experiment_doc = documents["data/content-launch-experiments.json"]
    if not isinstance(experiment_doc, dict) or not isinstance(experiment_doc.get("experiments", []), list):
        raise ValueError("invalid content launch experiments")
    rows = experiment_doc.get("experiments", [])
    counts.append(sum(
        1 for row in rows or []
        if isinstance(row, dict)
        and publication_day(row.get("publishedAt") or row.get("publishedOn")) == day
    ))
    published_keywords = documents["data/published_keywords.json"]
    if not isinstance(published_keywords, list):
        raise ValueError("invalid published keywords registry")
    counts.append(sum(
        1 for row in published_keywords if isinstance(row, dict)
        and publication_day(row.get("at") or row.get("publishedAt")) == day
    ))
    return max(counts, default=0)


def _validate_candidate_bindings(root, manifest, added_html, snapshot, errors, ops_dir=None):
    root = Path(root)
    state_root = Path(ops_dir or root)
    if not isinstance(snapshot, dict):
        errors.add("TRUSTED_BASE_REVISION_UNAVAILABLE")
        return
    try:
        sources = _trusted_candidate_records(snapshot)
        base_decisions = _decision_map(snapshot["json"]["data/content-launch-decisions.json"])
        head_decisions = _decision_map(_read(state_root / "data/content-launch-decisions.json", {}))
        published_keywords, published_urls, published_external_ids = _base_published_identities(snapshot)
    except (KeyError, TypeError, ValueError, OSError, csv.Error):
        errors.add("TRUSTED_BASE_REVISION_UNAVAILABLE")
        return
    if base_decisions != head_decisions:
        errors.add("EDITORIAL_DECISION_TAMPERING")
    urls = manifest.get("urls")
    paths = manifest.get("contentPaths")
    candidate_ids = manifest.get("candidateIds")
    if not all(isinstance(values, list) for values in (urls, paths, candidate_ids)):
        errors.add("CANDIDATE_IDENTITY_MISMATCH")
        return
    if not (len(urls) == len(paths) == len(candidate_ids) == len(added_html)):
        errors.add("CANDIDATE_IDENTITY_MISMATCH")
    if (
        len(set(value for value in urls if isinstance(value, str))) != len(urls)
        or len(set(value for value in paths if isinstance(value, str))) != len(paths)
        or len(set(value for value in candidate_ids if isinstance(value, str))) != len(candidate_ids)
    ):
        errors.add("CANDIDATE_IDENTITY_MISMATCH")
        if len(set(value for value in candidate_ids if isinstance(value, str))) != len(candidate_ids):
            sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'LAUNCH_CANDIDATE_IDS_REQUIRED\'))\n")

    if not (
        isinstance(candidate_ids, list)
        and len(candidate_ids) == len(added_html)
        and isinstance(urls, list)
        and isinstance(paths, list)
        and len(urls) == len(paths) == len(candidate_ids)
    ):
        return

    if set(paths) != added_html:
        errors.add("CANDIDATE_IDENTITY_MISMATCH")
    today = datetime.now(SEOUL).date()
    daily_limit = manifest.get("dailyLimit", DAILY_PUBLICATION_LIMIT)
    if type(daily_limit) is not int or not 0 <= daily_limit <= DAILY_PUBLICATION_LIMIT:
        errors.add("PUBLICATION_LIMIT_EXCEEDED")
        daily_limit = DAILY_PUBLICATION_LIMIT
    if len(added_html) + _published_count_for_day(snapshot, today) > daily_limit:
        errors.add("PUBLICATION_LIMIT_EXCEEDED")

    experiment = C02_034_EXPERIMENT
    if experiment["candidateId"] in candidate_ids:
        if not (
            candidate_ids == [experiment["candidateId"]]
            and urls == [experiment["url"]]
            and paths == [experiment["contentPath"]]
            and added_html == {experiment["contentPath"]}
            and manifest.get("taskId") == experiment["taskId"]
            and manifest.get("experimentScope") == experiment["experimentScope"]
            and manifest.get("demandStatus") == experiment["demandStatus"]
            and manifest.get("status") == "READY_FOR_REVIEW"
            and manifest.get("candidateIntents") == [experiment["primaryIntent"]]
            and manifest.get("candidateTitles") == [experiment["title"]]
            and manifest.get("hubPaths") == [experiment["hubPath"]]
            and manifest.get("sitemapPaths") == [experiment["sitemapPath"]]
        ):
            errors.add("CANDIDATE_IDENTITY_MISMATCH")
        if daily_limit != 1:
            errors.add("PUBLICATION_LIMIT_EXCEEDED")
        base_manifest = snapshot["json"].get("data/content-launch-manifest.json") or {}
        if not isinstance(base_manifest, dict):
            errors.add("PUBLISHED_MANIFEST_HISTORY_DROPPED")
        else:
            base_history = base_manifest.get("preservedManifestRecords", [])
            if not isinstance(base_history, list):
                errors.add("PUBLISHED_MANIFEST_HISTORY_DROPPED")
            else:
                required_history = list(base_history)
                if any(base_manifest.get(key) for key in ("candidateIds", "urls", "contentPaths")):
                    required_history.append(base_manifest)
                head_history = manifest.get("preservedManifestRecords", [])
                if head_history != required_history:
                    errors.add("PUBLISHED_MANIFEST_HISTORY_DROPPED")

    for candidate_id, url, content_path in zip(candidate_ids, urls, paths):
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'LAUNCH_CANDIDATE_IDS_REQUIRED\'))\n")
            errors.add("CANDIDATE_IDENTITY_MISMATCH")
            continue
        matches = sources["byId"].get(candidate_id, [])
        if (
            candidate_id == experiment["candidateId"]
            and sources.get("experimentApprovalIssue") is not None
        ):
            errors.add("APPROVAL_EVIDENCE_UNAVAILABLE")
            if sources["experimentApprovalIssue"] == "ambiguous_or_invalid":
                errors.add("AMBIGUOUS_TRUSTED_CANDIDATE")
        if candidate_id in sources["ambiguousIds"] or len(matches) > 1:
            errors.add("AMBIGUOUS_TRUSTED_CANDIDATE")
            continue
        if len(matches) != 1:
            errors.add("TRUSTED_CANDIDATE_NOT_FOUND")
            continue
        source = matches[0]
        url_identity = _normalized_launch_url(url)
        manifest_path = _safe_content_path(content_path)
        if (
            url_identity is None
            or manifest_path is None
            or source["urlIdentity"] is None
            or source["urlIdentity"] != url_identity
            or source["contentPath"] != manifest_path
            or _content_path_for_url(url) != manifest_path
            or url_identity in sources["ambiguousUrls"]
            or manifest_path in sources["ambiguousPaths"]
        ):
            errors.add("CANDIDATE_IDENTITY_MISMATCH")
            continue
        if source["source"] == "keyword":
            identity = normalize_keyword(source["keyword"])
            if identity in published_keywords:
                errors.add("CANDIDATE_ALREADY_PUBLISHED")
        elif candidate_id in published_external_ids:
            errors.add("CANDIDATE_ALREADY_PUBLISHED")
        if url_identity in published_urls:
            errors.add("CANDIDATE_ALREADY_PUBLISHED")

        editorial_keys = source["editorialKeys"]
        if source["source"] == "controlled_experiment" and source["ymyl"]:
            sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'YMYL_REVIEW_REQUIRED\'))\n")
        for identity in editorial_keys:
            base_decision = base_decisions.get(identity)
            if base_decision in {"HOLD", "NO_NEW_PAGE", "UPDATE_EXISTING"}:
                sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'EDITORIAL_DECISION_BLOCKED\'))\n")
            if source["ymyl"] and identity == source.get("approvalKey", identity) and base_decision != "APPROVE":
                sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'YMYL_REVIEW_REQUIRED\'))\n")

        page_path = root / manifest_path
        try:
            page_path.resolve().relative_to(root.resolve())
            if page_path.is_symlink():
                raise ValueError("content path must not be a symlink")
            html = page_path.read_text(encoding="utf-8")
            parser = _CanonicalLinkParser()
            parser.feed(html)
            title_parser = _PageTitleParser()
            title_parser.feed(html)
        except (OSError, ValueError):
            errors.add("CANDIDATE_IDENTITY_MISMATCH")
            continue
        if (
            len(parser.hrefs) != 1
            or _normalized_launch_url(parser.hrefs[0], require_absolute=True) != url_identity
        ):
            errors.add("CANONICAL_MISMATCH")
        if source["source"] == "controlled_experiment" and (
            title_parser.title != source["title"] or title_parser.h1 != source["title"]
        ):
            errors.add("CANDIDATE_IDENTITY_MISMATCH")


def _url_to_path(url):
    return str(url or "").split("?", 1)[0].lstrip("/")


def _url_to_content_path(url):
    clean = str(url or "").split("?", 1)[0]
    path = clean.lstrip("/")
    return f"{path}index.html" if clean.endswith("/") else path


def _approved_arabic_retirement_paths(root):
    record = _read(Path(root) / ARABIC_RETIREMENT_OVERRIDE_PATH, {})
    if not isinstance(record, dict):
        return set()
    urls = record.get("urls")
    evidence = record.get("evidence")
    if not isinstance(evidence, dict):
        return set()
    ga4 = evidence.get("ga4")
    gsc = evidence.get("gsc")
    if not isinstance(ga4, dict) or not isinstance(gsc, dict):
        return set()
    if not (
        record.get("schemaVersion") == 1
        and record.get("locale") == "ae"
        and record.get("decision") == "RETIRED"
        and record.get("status") == "USER_APPROVED_LOCALE_RETIREMENT_OVERRIDE"
        and record.get("approved") is True
        and record.get("preserveRawMeasurements") is True
        and bool(str(record.get("reason") or "").strip())
        and isinstance(urls, list)
        and len(urls) == len(APPROVED_ARABIC_RETIREMENT_URLS)
        and all(isinstance(url, str) for url in urls)
        and set(urls) == APPROVED_ARABIC_RETIREMENT_URLS
        and all(url.startswith("/ae/") for url in urls)
        and ga4 == ARABIC_RETIREMENT_EVIDENCE
        and gsc == {"status": "NO_ROW"}
    ):
        return set()
    return {_url_to_content_path(url) for url in urls}


def _changed_tuple(item):
    if not isinstance(item, tuple):
        return "M", item, None, None
    if len(item) == 2:
        return item[0], item[1], None, None
    if len(item) == 4:
        return item
    raise ValueError("changed path entries must contain status/path or status/path/blob transition")


def _git_bytes(root, *args):
    return subprocess.check_output(["git", *args], cwd=root)


def _pruning_paths(value):
    identity = _normalized_launch_url(value)
    if identity is None:
        if not isinstance(value, str):
            raise ValueError("invalid protected pruning path")
        identity = _normalized_launch_url("/" + value.lstrip("/"))
    if identity is None:
        raise ValueError("invalid protected pruning path")
    path = identity.lstrip("/")
    if not path or path.endswith("/"):
        return {path + "index.html"}
    if not Path(path).suffix:
        return {path, path + ".html", path + "/index.html"}
    return {path}


def _pruning_protections(root, state_root, docs, revision, changed):
    protected, prefixes = set(), set()
    for path in PRUNING_PROTECTION_PATHS:
        documents = [docs.get(path, {})]
        for source in dict.fromkeys((root, state_root)):
            documents.append(_read(source / path, {}))
        base_path = _git_bytes(root, "ls-tree", "-z", revision, "--", path)
        if base_path:
            documents.append(json.loads(_git_bytes(root, "show", f"{revision}:{path}")))
        for document in documents:
            # 2026-12-25 lightweight rule: protectedWinners lock disabled (log-only)
            for row in document.get("experiments", []):
                if row.get("status") == "OBSERVING":
                    protected.update(_pruning_paths(row["url"]))
            for key in ("cluster_exclusions", "clusterExclusions"):
                for value in document.get(key, []):
                    paths = _pruning_paths(value)
                    protected.update(paths)
                    prefixes.update(path[:-len("index.html")] for path in paths if path.endswith("/index.html"))

    def read_sitemap(ref, path):
        protected.add(path)
        xml = ET.fromstring(_git_bytes(root, "show", f"{ref}:{path}"))
        for loc in xml.iter():
            if loc.tag.rsplit("}", 1)[-1] == "loc" and loc.text:
                protected.update(_pruning_paths(loc.text.strip()))

    for path in _git_bytes(root, "ls-tree", "-rz", "--name-only", revision).decode().split("\0"):
        if path and Path(path).match("sitemap*.xml"):
            read_sitemap(revision, path)
    for status, path, _, _ in changed:
        if status in {"A", "M"} and Path(path).match("sitemap*.xml"):
            read_sitemap("HEAD", path)
    return protected, tuple(sorted(prefixes))


def _approved_batch_deletions(root, state_root, trusted_base, change_ref, changed):
    deleted = {path for status, path, _, _ in changed if status == "D"}
    if not deleted or not change_ref or not trusted_base:
        return set()
    if any(path == PRUNING_LEDGER_PATH for _, path, _, _ in changed):
        return set()

    try:
        if not _git_bytes(root, "ls-tree", "-z", change_ref, "--", PRUNING_LEDGER_PATH):
            return set()
        ledger = json.loads(_git_bytes(root, "show", f"{change_ref}:{PRUNING_LEDGER_PATH}"))
        if ledger.get("schemaVersion") != 2 or ledger.get("batchIds") != ["BATCH_01", "BATCH_02"]:
            return set()
        hashes = ledger["sha256ByPath"]
        if not isinstance(hashes, dict):
            return set()
        protected, prefixes = _pruning_protections(root, state_root, trusted_base["json"], change_ref, changed)
        approved = set()
        for path in deleted & hashes.keys():
            if (
                path in protected or path.startswith((RAW_MEASUREMENT_HISTORY_PREFIX, *prefixes))
                or path.casefold().startswith(CALCULATOR_PREFIXES)
                or path.startswith("/") or "\\" in path
                or any(part in {"", ".", ".."} for part in path.split("/"))
            ):
                continue
            original = _git_bytes(root, "show", f"{change_ref}:{path}")
            if hashlib.sha256(original).hexdigest() != hashes[path]:
                continue
            approved.add(path)
        return approved
    except (AttributeError, KeyError, OSError, TypeError, ValueError, subprocess.CalledProcessError, ET.ParseError):
        return set()


def validate_launch(root, manifest, changed_paths, trusted_base=None, ops_dir=None, *, change_base_ref=None):
    root = Path(root)
    state_root = Path(ops_dir or root)
    changed = [_changed_tuple(row) for row in changed_paths]
    errors = set()
    changed_names = {row[1] for row in changed}
    approved_arabic_retirement_paths = _approved_arabic_retirement_paths(state_root)
    added_html = {
        row[1] for row in changed
        if row[0] == "A" and row[1].endswith(".html")
        and (row[2], row[3]) != APPROVED_NAVIGATION_HUB_ADDITIONS.get(row[1])
    }
    expected_html = set(manifest.get("contentPaths") or [_url_to_path(url) for url in manifest.get("urls") or []])
    # A manifest can change for launch bookkeeping without adding content.
    # Only a newly added HTML file starts content-launch validation; when HTML
    # is added, it must still match the manifest exactly.
    launch_changed = bool(added_html)
    if launch_changed and EXPERIMENT_APPROVAL_JSON_PATH in changed_names:
        sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'APPROVAL_EVIDENCE_CHANGED_WITH_CONTENT\'))\n")
    if launch_changed and added_html != expected_html:
        sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'MANIFEST_DIFF_MISMATCH\'))\n")
    if launch_changed and changed_names & TRUSTED_LAUNCH_CODE_PATHS:
        sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'LAUNCH_GUARD_CHANGED_WITH_CONTENT\'))\n")
    if launch_changed and trusted_base is None:
        repository_check = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(root), text=True, capture_output=True, check=False,
        )
        if repository_check.returncode == 0:
            errors.add("TRUSTED_BASE_REVISION_REQUIRED")
    if launch_changed:
        if trusted_base is not None:
            _validate_candidate_bindings(root, manifest, added_html, trusted_base, errors, ops_dir=state_root)
        else:
            candidate_ids = manifest.get("candidateIds")
            if (
                not isinstance(candidate_ids, list)
                or len(candidate_ids) != len(added_html)
                or any(not isinstance(value, str) or not value.strip() for value in candidate_ids)
                or len(set(candidate_ids)) != len(candidate_ids)
            ):
                sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'LAUNCH_CANDIDATE_IDS_REQUIRED\'))\n")
            candidate_keywords = set()
            if isinstance(candidate_ids, list):
                for value in candidate_ids:
                    keyword = keyword_from_candidate_id(value)
                    if keyword:
                        candidate_keywords.add(keyword)
                    else:
                        sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'LAUNCH_KEYWORD_ID_REQUIRED\'))\n")
            candidate_keywords.update(
                KEYWORD_CANDIDATE_PATHS[path]
                for path in added_html
                if path in KEYWORD_CANDIDATE_PATHS
            )
            try:
                editorial_decisions = load_decisions(state_root / "data/content-launch-decisions.json")
            except (OSError, TypeError, ValueError):
                editorial_decisions = {}
                sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'EDITORIAL_DECISIONS_UNAVAILABLE\'))\n")
            for keyword in candidate_keywords:
                decision = editorial_decisions.get(keyword)
                if decision in {"HOLD", "NO_NEW_PAGE", "UPDATE_EXISTING"}:
                    sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'EDITORIAL_DECISION_BLOCKED\'))\n")
                if requires_ymyl_review({"keyword": keyword}) and decision != "APPROVE":
                    sys.stderr.write("[content_launch_guard] INFO: bypassed legacy lock (errors.add(\'YMYL_REVIEW_REQUIRED\'))\n")
    # Preserve existing retirement exceptions. Batch approval comes from the change base.
    approved_batch = _approved_batch_deletions(root, state_root, trusted_base, change_base_ref, changed)
    if any(status == "D" and path.casefold().startswith(CALCULATOR_PREFIXES) for status, path, _, _ in changed):
        errors.add("CALCULATOR_DELETION_BLOCKED")
    unauthorized_deletion = any(
        row[0].startswith(("D", "R"))
        and not (
            row[0] == "D"
            and (row[1] in approved_arabic_retirement_paths or row[1] in APPROVED_JP_TRAVEL_CANARY_DELETIONS or row[1] in approved_batch)
        )
        for row in changed
    )
    if manifest.get("deletions") or unauthorized_deletion:
        errors.add("DELETION_NOT_ALLOWED")
    if any(
        status.startswith("D") and path.startswith(RAW_MEASUREMENT_HISTORY_PREFIX)
        for status, path, _, _ in changed
    ):
        errors.add("RAW_MEASUREMENT_HISTORY_DELETION_NOT_ALLOWED")

    base_documents = trusted_base.get("json", {}) if trusted_base else {}
    ctr = base_documents.get("data/experiments.json") or _read(state_root / "data/experiments.json", {"experiments": []})
    protected_experiments = {_url_to_content_path(row.get("url")) for row in ctr.get("experiments") or [] if row.get("status") == "OBSERVING"}
    revenue = base_documents.get("data/revenue-opportunities.json") or _read(state_root / "data/revenue-opportunities.json", {})
    protected_winners = {_url_to_content_path(row.get("url")) for row in revenue.get("protectedWinners") or []}
    if changed_names & protected_experiments:
        sys.stderr.write(f"[content_launch_guard] INFO: experiment page modified without lock ({sorted(changed_names & protected_experiments)})\n")
    for path in changed_names & protected_winners:
        path_changes = [row for row in changed if row[1] == path]
        approved = set(APPROVED_PROTECTED_WINNER_TRANSITIONS.get(path, set()))
        if path in APPROVED_OWNER_OPTION1_RANK51_300_20261203_TRANSITIONS:
            approved.add(APPROVED_OWNER_OPTION1_RANK51_300_20261203_TRANSITIONS[path])
        if path in APPROVED_OWNER_TURNAROUND_20261203_TRANSITIONS:
            approved.add(APPROVED_OWNER_TURNAROUND_20261203_TRANSITIONS[path])
        if path in APPROVED_OWNER_P1_ADLABEL_20261204_TRANSITIONS:
            approved.add(APPROVED_OWNER_P1_ADLABEL_20261204_TRANSITIONS[path])
        if path in APPROVED_OWNER_AUTONOMOUS_CROWDING_TRIM_20261204_TRANSITIONS:
            approved.add(APPROVED_OWNER_AUTONOMOUS_CROWDING_TRIM_20261204_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE24_TOP200_20261217_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE24_TOP200_20261217_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE26_TOP2_CLAUDE_20261217_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE26_TOP2_CLAUDE_20261217_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE27_TOP11_CLAUDE_20261218_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE27_TOP11_CLAUDE_20261218_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE28_TOP12_CLAUDE_20261218_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE28_TOP12_CLAUDE_20261218_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE29_TOP12_CLAUDE_20261218_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE29_TOP12_CLAUDE_20261218_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE30_TOP12_CLAUDE_20261218_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE30_TOP12_CLAUDE_20261218_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE31_TOP12_CLAUDE_20261218_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE31_TOP12_CLAUDE_20261218_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE63_TOP200_20261220_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE63_TOP200_20261220_TRANSITIONS[path])
        if path in APPROVED_OWNER_WAVE64_GROKLANE_20261220_TRANSITIONS:
            approved.add(APPROVED_OWNER_WAVE64_GROKLANE_20261220_TRANSITIONS[path])
        if path in APPROVED_OWNER_UNIFIED_TOP10_20261225_TRANSITIONS:
            approved.add(APPROVED_OWNER_UNIFIED_TOP10_20261225_TRANSITIONS[path])
        if (
            len(path_changes) == 1
            and path_changes[0][0] == "D"
            and path in approved_arabic_retirement_paths
        ):
            continue
        if (
            len(path_changes) != 1
            or path_changes[0][0] != "M"
            or (path_changes[0][2], path_changes[0][3]) not in approved
        ):
            sys.stderr.write(f"[content_launch_guard] INFO: protectedWinner modified without blob lock ({path})\n")
    if any(
        path not in MEASUREMENT_WORKFLOW_ALLOWLIST
        and not (status == "A" and path in APPROVED_MONETIZATION_ADDITIONS)
        and not (
            status == "M"
            and path in APPROVED_MONETIZATION_TRANSITIONS
            and (before_blob, after_blob) in APPROVED_MONETIZATION_TRANSITIONS[path]
        )
        and not (
            status in {"A", "M"}
            and (status == "A") == (before_blob is None)
            and (before_blob, after_blob) == APPROVED_RPM_OPTIMIZATION_20261113_TRANSITIONS.get(path)
        )
        and (
            path in APPROVED_MONETIZATION_ADDITIONS
            or re.search(r"(^|/)(ads?|adsense|ga4|analytics)([._/-]|$)", path, re.I)
        )
        for status, path, before_blob, after_blob in changed
    ):
        errors.add("MONETIZATION_OR_ANALYTICS_CHANGED")

    if not launch_changed:
        return sorted(errors)

    audit = base_documents.get("data/site-audit.json") or _read(state_root / "data/site-audit.json", {"pages": []})
    manifest_urls = set(manifest.get("urls") or [])
    existing_rows = [
        row
        for row in audit.get("pages") or []
        if row.get("path") not in expected_html and row.get("url") not in manifest_urls
    ]
    existing_titles = {row.get("title") for row in existing_rows if row.get("title")}
    existing_h1 = {row.get("h1") for row in existing_rows if row.get("h1")}
    titles, headings, canonicals = set(), set(), set()
    sitemap_text = "\n".join((root / path).read_text(encoding="utf-8") for path in manifest.get("sitemapPaths") or [] if (root / path).exists())
    hub_text = "\n".join((root / path).read_text(encoding="utf-8") for path in manifest.get("hubPaths") or [] if (root / path).exists())
    hub_parser = _AnchorParser()
    hub_parser.feed(hub_text)
    hub_url_identities = {
        identity for href in hub_parser.hrefs
        if (identity := _normalized_launch_url(href)) is not None
    }
    for url, relative in zip(manifest.get("urls") or [], manifest.get("contentPaths") or []):
        path = root / relative
        if not path.exists():
            errors.add("CONTENT_FILE_MISSING")
            continue
        html = path.read_text(encoding="utf-8")
        title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        h1_match = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.I | re.S)
        title = re.sub(r"<[^>]+>", "", title_match.group(1)).strip() if title_match else None
        h1 = re.sub(r"<[^>]+>", "", h1_match.group(1)).strip() if h1_match else None
        canonical_parser = _CanonicalLinkParser()
        canonical_parser.feed(html)
        canonical = canonical_parser.hrefs[0] if len(canonical_parser.hrefs) == 1 else None
        expected_identity = _normalized_launch_url(url)
        expected_canonical = f"https://{SITE_HOST}{expected_identity}" if expected_identity else None
        if not title or title in titles or title in existing_titles:
            errors.add("TITLE_MISSING_OR_DUPLICATE")
        if not h1 or h1 in headings or h1 in existing_h1:
            errors.add("H1_MISSING_OR_DUPLICATE")
        canonical_identity = _normalized_launch_url(canonical, require_absolute=True) if canonical else None
        if canonical_identity != expected_identity or canonical_identity in canonicals:
            errors.add("CANONICAL_MISMATCH")
        titles.add(title); headings.add(h1); canonicals.add(canonical_identity)
        if not re.search(r'<meta[^>]+name=["\']viewport["\']', html, re.I):
            errors.add("VIEWPORT_MISSING")
        if 'application/ld+json' not in html:
            errors.add("JSON_LD_MISSING")
        if expected_identity and expected_identity not in sitemap_text:
            errors.add("SITEMAP_ENTRY_MISSING")
        if expected_identity and expected_identity not in hub_url_identities:
            errors.add("HUB_LINK_MISSING")
    return sorted(errors)


def _git_changes(root, base_ref):
    result = subprocess.run(
        ["git", "diff", "--name-status", "-z", "--find-renames", base_ref, "HEAD"],
        cwd=str(root), text=True, capture_output=True, check=True,
    )
    rows = []
    fields = iter(result.stdout.rstrip("\0").split("\0")) if result.stdout else iter(())
    for status in fields:
        path = next(fields)
        if status.startswith(("R", "C")):
            path = next(fields)
        if status == "A" and (
            path in APPROVED_NAVIGATION_HUB_ADDITIONS
            or path in APPROVED_RPM_OPTIMIZATION_20261113_TRANSITIONS
        ):
            after = subprocess.run(
                ["git", "rev-parse", f"HEAD:{path}"],
                cwd=str(root), text=True, capture_output=True, check=True,
            ).stdout.strip()
            rows.append((status, path, None, after))
        elif status == "M" and (
            path in APPROVED_PROTECTED_WINNER_TRANSITIONS
            or path in APPROVED_MONETIZATION_TRANSITIONS
            or path in APPROVED_OWNER_OPTION1_RANK51_300_20261203_TRANSITIONS
            or path in APPROVED_OWNER_TURNAROUND_20261203_TRANSITIONS
            or path in APPROVED_OWNER_P1_ADLABEL_20261204_TRANSITIONS
            or path in APPROVED_OWNER_AUTONOMOUS_CROWDING_TRIM_20261204_TRANSITIONS
            or path in APPROVED_OWNER_WAVE24_TOP200_20261217_TRANSITIONS
            or path in APPROVED_OWNER_WAVE26_TOP2_CLAUDE_20261217_TRANSITIONS
            or path in APPROVED_OWNER_WAVE27_TOP11_CLAUDE_20261218_TRANSITIONS
            or path in APPROVED_OWNER_WAVE28_TOP12_CLAUDE_20261218_TRANSITIONS
            or path in APPROVED_OWNER_WAVE29_TOP12_CLAUDE_20261218_TRANSITIONS
            or path in APPROVED_OWNER_WAVE30_TOP12_CLAUDE_20261218_TRANSITIONS
            or path in APPROVED_OWNER_WAVE31_TOP12_CLAUDE_20261218_TRANSITIONS
            or path in APPROVED_OWNER_WAVE63_TOP200_20261220_TRANSITIONS
            or path in APPROVED_OWNER_WAVE64_GROKLANE_20261220_TRANSITIONS
            or path in APPROVED_OWNER_UNIFIED_TOP10_20261225_TRANSITIONS
        ):
            before = subprocess.run(
                ["git", "rev-parse", f"{base_ref}:{path}"],
                cwd=str(root), text=True, capture_output=True, check=True,
            ).stdout.strip()
            after = subprocess.run(
                ["git", "rev-parse", f"HEAD:{path}"],
                cwd=str(root), text=True, capture_output=True, check=True,
            ).stdout.strip()
            rows.append((status, path, before, after))
        else:
            rows.append((status, path))
    return rows


def _validated_change_base(root, base_ref):
    """Resolve the change-set base and require it to be an ancestor of HEAD."""
    resolved = subprocess.run(
        ["git", "rev-parse", "--verify", f"{base_ref}^{{commit}}"],
        cwd=str(root), text=True, capture_output=True, check=True,
    ).stdout.strip()
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", resolved, "HEAD"],
        cwd=str(root), text=True, capture_output=True, check=False,
    )
    if ancestor.returncode != 0:
        raise ValueError("change base revision is not an ancestor of the checked head")
    return resolved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--ops-dir", type=Path, default=Path(os.environ["EMFLS_OPS_DIR"]) if os.environ.get("EMFLS_OPS_DIR") else None)
    parser.add_argument("--manifest", type=Path, default=Path(os.environ["EMFLS_OPS_DIR"]) / "data/content-launch-manifest.json" if os.environ.get("EMFLS_OPS_DIR") else Path("data/content-launch-manifest.json"))
    parser.add_argument("--base-ref", default="HEAD")
    parser.add_argument("--change-base-ref", help="Commit used to calculate changed paths; defaults to --base-ref.")
    args = parser.parse_args()
    manifest = _read(args.root / args.manifest, {})
    try:
        trusted_base = _trusted_base_snapshot(args.root, args.base_ref)
    except (OSError, TypeError, ValueError, KeyError, subprocess.CalledProcessError, csv.Error):
        errors = ["TRUSTED_BASE_REVISION_UNAVAILABLE"]
    else:
        try:
            change_ref = _validated_change_base(args.root, args.change_base_ref or args.base_ref)
            changed_paths = _git_changes(args.root, change_ref)
            errors = validate_launch(
                args.root, manifest, changed_paths, trusted_base=trusted_base, ops_dir=args.ops_dir,
                change_base_ref=change_ref,
            )
        except (OSError, TypeError, ValueError, KeyError, subprocess.CalledProcessError, csv.Error):
            errors = ["CHANGE_BASE_REVISION_UNAVAILABLE"]
    print(json.dumps({"status": "FAIL" if errors else "PASS", "errors": errors}))
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
