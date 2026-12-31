// scripts/build_site.py が data/ から作る。手で編集しない。
(function (root) {
  root.NC_DATA = {
   "year": 2026,
   "params": {
    "note": "手で記入する値。計算に使う年は2026年(所得税は令和8年分、社会保険料は令和8年度)。値ごとに出典と確認の状態を書く。",
    "income_tax": {
     "brackets": [
      [
       1950000,
       0.05,
       0
      ],
      [
       3300000,
       0.1,
       97500
      ],
      [
       6950000,
       0.2,
       427500
      ],
      [
       9000000,
       0.23,
       636000
      ],
      [
       18000000,
       0.33,
       1536000
      ],
      [
       40000000,
       0.4,
       2796000
      ],
      [
       null,
       0.45,
       4796000
      ]
     ],
     "brackets_format": "[課税所得の上限, 税率, 控除額]。税額 = 課税所得 × 税率 − 控除額",
     "brackets_status": "2026-12-26 に出典のページで確認(令和8年4月1日現在法令等)",
     "brackets_source": "国税庁 タックスアンサー No.2260 所得税の税率",
     "reconstruction_surtax_rate": 0.021,
     "reconstruction_surtax_status": "2026-12-26 に出典のページで確認",
     "reconstruction_surtax_note": "2027年1月から復興特別所得税は1.1%になり、防衛特別所得税1%が加わる(合計は2.1%のまま)",
     "employment_income_deduction": {
      "min": 740000,
      "min_note": "本則69万円 + 令和8年分・9年分の特例5万円",
      "table": [
       [
        1800000,
        0.4,
        -100000
       ],
       [
        3600000,
        0.3,
        80000
       ],
       [
        6600000,
        0.2,
        440000
       ],
       [
        8500000,
        0.1,
        1100000
       ],
       [
        null,
        0,
        1950000
       ]
      ],
      "table_format": "[給与収入の上限, 率, 加算額]。控除額 = max(min, 収入 × 率 + 加算額)",
      "table_status": "2026-12-26 に出典のページで確認。国税庁の表では収入220万円までが74万円で、この表の計算結果と一致する",
      "min_status": "2026-12-26 に出典のページで確認"
     },
     "basic_deduction": [
      [
       4890000,
       1040000
      ],
      [
       6550000,
       670000
      ],
      [
       23500000,
       620000
      ],
      [
       24000000,
       480000
      ],
      [
       24500000,
       320000
      ],
      [
       25000000,
       160000
      ],
      [
       null,
       0
      ]
     ],
     "basic_deduction_format": "[合計所得金額の上限, 控除額]。令和8年分・9年分。本則62万円に、489万円以下は42万円、489万円超655万円以下は5万円を加算",
     "basic_deduction_status": "2026-12-26 に出典のページで確認",
     "source": [
      "https://www.mof.go.jp/tax_policy/tax_reform/outline/fy2026/08taikou_01.htm",
      "https://www.mof.go.jp/tax_policy/tax_reform/outline/fy2026/08taikou_gaiyou.htm",
      "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2260.htm",
      "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1410.htm"
     ]
    },
    "resident_tax": {
     "income_rate": 0.1,
     "prefecture_rate": 0.04,
     "municipal_rate": 0.06,
     "per_capita_yen": 4000,
     "forest_environment_tax_yen": 1000,
     "forest_environment_tax_note": "国税。住民税と一緒に徴収される。国に渡した額に入れる",
     "basic_deduction": 430000,
     "employment_income_deduction_min": 740000,
     "employment_income_deduction_note": "2026年の所得にかかる令和9年度分。本則69万円 + 特例5万円",
     "status": "税率、均等割、森林環境税、給与所得控除の最低保障額は2026-12-26 に出典のページで確認。基礎控除43万円は未確認",
     "source": [
      "https://www.mof.go.jp/tax_policy/tax_reform/outline/fy2026/08taikou_gaiyou.htm",
      "https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/czaisei_seido/150790_06.html"
     ]
    },
    "consumption_tax": {
     "standard": {
      "total": 0.1,
      "national": 0.078,
      "local": 0.022
     },
     "reduced": {
      "total": 0.08,
      "national": 0.0624,
      "local": 0.0176
     },
     "status": "2026-12-26 に出典のページで確認",
     "assumed_spending_shares": {
      "standard": 0.65,
      "reduced": 0.2,
      "non_taxable": 0.15
     },
     "assumed_spending_shares_status": "仮の値。家計調査の支出の内訳から求めた値に置き換える",
     "source": [
      "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shohi/6303.htm"
     ]
    },
    "financial_income_tax": {
     "national": 0.15315,
     "local": 0.05,
     "status": "2026-12-26 に出典のページで確認(所得税15%に復興特別所得税2.1%を加えて15.315%、住民税5%)",
     "source": [
      "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1463.htm"
     ]
    },
    "business_tax": {
     "rate": 0.05,
     "owner_deduction": 2900000,
     "note": "第1種事業(物品販売業など)の税率",
     "status": "2026-12-26 に出典のページで確認",
     "source": [
      "https://www.tax.metro.tokyo.lg.jp/kazei/work/kojin_ji"
     ]
    },
    "employee_social_insurance": {
     "pension": {
      "rate": 0.183,
      "split": "労使折半",
      "monthly_cap": 650000,
      "bonus_cap_per_payment": 1500000,
      "status": "2026-12-26 に出典のページで確認",
      "source": [
       "https://www.nenkin.go.jp/service/kounen/hokenryo/ryogaku/ryogakuhyo/20200825.html",
       "https://www.nenkin.go.jp/service/kounen/hokenryo/hoshu/20150515-01.html"
      ]
     },
     "health": {
      "rate": 0.099,
      "split": "労使折半",
      "basis": "協会けんぽの全国平均(令和8年度)。都道府県別は9.21%〜10.28%",
      "monthly_cap": 1390000,
      "annual_bonus_cap": 5730000,
      "status": "2026-12-26 に出典のページで確認(標準報酬月額の上限は50等級の139万円、標準賞与額の上限は年度の累計573万円)",
      "source": [
       "https://www.kyoukaikenpo.or.jp/about/business/insurance_rate/rate_prefectures/r08/index.html",
       "https://www.kyoukaikenpo.or.jp/shibu/hiroshima/assets/2026050702.pdf"
      ]
     },
     "care": {
      "rate": 0.0162,
      "split": "労使折半",
      "ages": [
       40,
       64
      ],
      "status": "2026-12-26 に出典のページで確認",
      "source": [
       "https://www.kyoukaikenpo.or.jp/shibu/chiba/public_relations/002"
      ]
     },
     "child_support": {
      "rate": 0.0023,
      "split": "労使折半",
      "note": "子ども・子育て支援金。令和8年4月分から",
      "status": "2026-12-26 に出典のページで確認",
      "source": [
       "https://www.kyoukaikenpo.or.jp/shibu/chiba/public_relations/002"
      ]
     },
     "employment": {
      "employee_rate": 0.005,
      "employer_rate": 0.0085,
      "basis": "一般の事業(令和8年度)",
      "status": "2026-12-26 に出典のページで確認",
      "source": [
       "https://www.mhlw.go.jp/content/001692566.pdf"
      ]
     },
     "child_contribution": {
      "employer_rate": 0.0036,
      "note": "子ども・子育て拠出金。事業主だけが負担",
      "status": "2026-12-26 に出典のページで確認",
      "source": [
       "https://www.nenkin.go.jp/service/kounen/hokenryo/ryogaku/ryogakuhyo/20200825.html"
      ]
     },
     "workers_compensation": {
      "employer_rate": 0.0044,
      "basis": "全業種の平均",
      "status": "未確認。全業種の平均として記憶から記入した値。令和8年度に労災保険率の変更がないことは確認済み。料率は業種ごとに違う",
      "source": [
       "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/koyou_roudou/roudoukijun/rousai/rousaihoken06/rousai_hokenritsu_kaitei.html"
      ]
     }
    },
    "national_pension": {
     "monthly_yen": 17920,
     "ages": [
      20,
      59
     ],
     "status": "2026-12-26 に出典のページで確認",
     "source": [
      "https://www.city.hiroshima.lg.jp/living/hoken-nenkin/1021145/1006017/1025571/1048233.html"
     ]
    },
    "national_health_insurance": {
     "basis": "横浜市の令和8年度の料率を代表値として使う。料率は市区町村ごとに違う",
     "income_rate": {
      "medical": 0.0833,
      "support": 0.0262,
      "care": 0.0284,
      "child": 0.0034
     },
     "per_capita_yen": {
      "medical": 40870,
      "support": 13380,
      "care": 16200,
      "child": 1770
     },
     "cap_yen": {
      "medical": 670000,
      "support": 260000,
      "care": 170000,
      "child": 30000
     },
     "base_deduction": 430000,
     "care_ages": [
      40,
      64
     ],
     "status": "2026-12-26 に出典のページで確認",
     "source": [
      "https://www.city.yokohama.lg.jp/kurashi/koseki-zei-hoken/kokuho/hokenryo/r7hokennryouritu.html",
      "https://www.mhlw.go.jp/content/12401000/001768124.pdf"
     ]
    },
    "education": {
     "national_university_grant_yen": 1097100000000,
     "national_university_grant_note": "国立大学法人運営費交付金(令和8年度予算)。研究と附属病院の分を含む",
     "private_university_subsidy_yen": 298700000000,
     "private_university_subsidy_note": "私立大学等経常費補助(令和8年度予算)。短期大学と高等専門学校を含む",
     "private_high_school_subsidy_per_student_yen": 363708,
     "private_high_school_subsidy_note": "愛知県の令和8年度の一般補助の単価(全日制・定時制)を代表値として使う。都道府県ごとに違う",
     "private_junior_high_subsidy_per_student_yen": 361480,
     "private_junior_high_subsidy_note": "青森県の令和8年度の補助単価を代表値として使う。私立小学校にも同じ値を使う",
     "high_school_tuition_support_cap_yen": 457200,
     "high_school_tuition_support_note": "高等学校等就学支援金。私立全日制の支給上限(令和8年度、年457,200円)。所得による制限はない。調査担当が2026-12-31に出典で確認した値(data/raw/childcare_school_research.json の items.high_school_support_history の fy2026)。それまでは457,000円(45.7万円に丸めた額)を入れていた",
     "status": "2026-12-26 に出典のページで確認。就学支援金の上限額は、2026-12-31に調査担当が出典(文部科学省「高等学校等就学支援金等」令和8年度予算、新制度の概要)で確認した値に直した",
     "source": [
      "https://www.mext.go.jp/content/20260205-mxt_koutou01-000047169_12.pdf",
      "https://www.mext.go.jp/content/20260317-mxt_sigsanji-000048293_2.pdf",
      "https://www.pref.aichi.jp/uploaded/attachment/569791.pdf",
      "https://www.pref.aomori.lg.jp/soshiki/kodomo/kenmin/files/R8shigakujosei.pdf",
      "https://www.mof.go.jp/public_relations/finance/202604/202604g.pdf",
      "https://www.pref.toyama.jp/documents/49886/r7_zuhyo42-43.pdf",
      "https://www.mext.go.jp/content/20260408-mxt_shuukyo03-100002595_1.pdf"
     ],
     "national_university_students": 608869,
     "private_university_students": 2193170,
     "university_students_note": "令和7年度学校基本調査(2025年5月1日現在)。学部、大学院、専攻科などの合計。私立には別に短期大学の学生数を足す"
    },
    "pension_benefit": {
     "basic_full_monthly_yen": 70608,
     "basic_full_months": 480,
     "basic_ages": [
      20,
      59
     ],
     "earnings_related_multiplier": 0.005481,
     "start_age": 65,
     "life_expectancy_at_65": {
      "male": 19.68,
      "female": 24.52
     },
     "receiving_years": 22.1,
     "receiving_years_basis": "65歳の平均余命(令和7年簡易生命表)の男女の単純平均。65歳から受け始め、この年数だけ受け取るとする",
     "source": [
      {
       "item": "老齢基礎年金(満額)の月額。令和8年度",
       "url": "https://www.nenkin.go.jp/oshirase/taisetu/kojin/2026/202604/0401.html",
       "status": "2026-12-31に出典で確認"
      },
      {
       "item": "報酬比例部分の乗率(平成15年4月以降の加入期間、5.481/1000)",
       "url": "https://www.nenkin.go.jp/service/yougo/hagyo/hoshuhirei.html",
       "status": "2026-12-31に出典で確認"
      },
      {
       "item": "65歳の平均余命。令和7年簡易生命表",
       "url": "https://www.mhlw.go.jp/toukei/saikin/hw/life/life25/dl/life25-02.pdf",
       "status": "2026-12-31に出典で確認"
      }
     ]
    },
    "children": {
     "allowance": {
      "monthly_yen": {
       "under_3": 15000,
       "age_3_and_over": 10000,
       "third_child_and_later": 30000
      },
      "max_age": 18,
      "count_siblings_until_age": 22,
      "note": "高校生年代(18歳になった後の最初の3月31日)まで。第3子以降は、22歳になった後の最初の3月31日までの子を上から数える。所得制限はない(2024年10月分から)。計算では年度の区切りを使わず、満年齢で近似する"
     },
     "childbirth_lump_sum_yen": 500000,
     "rearing_cost": {
      "annual_yen_by_age": [
       585909,
       840003,
       709467,
       922505,
       844986,
       794869,
       1127815,
       992804,
       1150172,
       1045075,
       1123446,
       1062967,
       1407520,
       1416037,
       1404614,
       1944302,
       1815032,
       1643922
      ],
      "ages": "0歳から5歳は満年齢、6歳から17歳は小学1年から高校3年の値を当てた",
      "definition": "家計が子ども1人に払った年間の費用(預貯金と保険を除く)。第一子が対象の調査",
      "survey": "日本における0〜18歳の子育てに要する費用の調査 2024(国立成育医療研究センター)"
     },
     "source": [
      {
       "item": "児童手当の月額と対象",
       "url": "https://www.cfa.go.jp/policies/kokoseido/jidouteate/annai",
       "status": "2026-12-31に出典で確認"
      },
      {
       "item": "出産育児一時金",
       "url": "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/kenkou_iryou/iryouhoken/shussan",
       "status": "2026-12-31に出典で確認"
      },
      {
       "item": "子育ての費用",
       "url": "https://www.ncchd.go.jp/press/2025/1016.html",
       "status": "2026-12-31に出典で確認。預貯金と保険を除いた額は、表の総額から引いた計算値"
      }
     ]
    },
    "excise": {
     "note": "たばこ、酒、ガソリン、自動車にかかる税(docs/method.md の 13.10)。2026年の額で、単位は円。過去の年にも同じ額を当てる。2026年の途中で税率が変わるものは、月数で按分した額を入れる。値は data/raw/taxes_research.json から写した",
     "days_per_year": 365,
     "days_per_year_note": "1日の本数は365をかけ、1週間の量は 365 ÷ 7 をかけて、1年の量にする",
     "tobacco": {
      "yen_per_cigarette": {
       "national_tobacco_tax": 6.802,
       "national_special_tax": 0.82,
       "prefectural": 1.07,
       "municipal": 6.552
      },
      "yen_per_cigarette_format": "紙巻たばこ1本当たりの額(1,000本当たりの額 ÷ 1,000)。国の分は national_tobacco_tax(たばこ税)+ national_special_tax(たばこ特別税)、地方の分は prefectural(道府県たばこ税)+ municipal(市町村たばこ税)",
      "proration": "按分していない。2026年の途中に税率の変更はない(次の変更は2027年4月で、国のたばこ税が1本0.5円上がる予定)",
      "status": "調査担当が2026-12-31に出典で確認した値(data/raw/taxes_research.json の status が confirmed)。令和8年4月現在の税率",
      "source": [
       "https://www.mof.go.jp/tax_policy/summary/consumption/d09.htm",
       "https://www.mof.go.jp/tax_policy/summary/consumption/d08_1.pdf",
       "https://www.mof.go.jp/tax_policy/summary/consumption/tabako.pdf"
      ]
     },
     "liquor": {
      "months": {
       "until_2026_09": 9,
       "from_2026_10": 3
      },
      "kinds": {
       "beer": {
        "label": "ビール",
        "unit": "350ml缶",
        "unit_liters": 0.35,
        "yen_per_liter_until_2026_09": 181,
        "yen_per_liter_from_2026_10": 155,
        "yen_per_liter": 174.5
       },
       "chuhai": {
        "label": "チューハイ、缶のハイボール",
        "unit": "350ml缶",
        "unit_liters": 0.35,
        "yen_per_liter_until_2026_09": 80,
        "yen_per_liter_from_2026_10": 100,
        "yen_per_liter": 85,
        "note": "その他の発泡性酒類と、アルコール分の低い蒸留酒類とリキュールの特例の税率。改定前は10度未満、改定後は11度未満"
       },
       "sake": {
        "label": "清酒",
        "unit": "合(180ml)",
        "unit_liters": 0.18,
        "yen_per_liter_until_2026_09": 100,
        "yen_per_liter_from_2026_10": 100,
        "yen_per_liter": 100
       },
       "wine": {
        "label": "ワイン",
        "unit": "ボトル(750ml)",
        "unit_liters": 0.75,
        "yen_per_liter_until_2026_09": 100,
        "yen_per_liter_from_2026_10": 100,
        "yen_per_liter": 100
       },
       "shochu": {
        "label": "焼酎(25度)",
        "unit": "合(180ml)",
        "unit_liters": 0.18,
        "yen_per_liter_until_2026_09": 250,
        "yen_per_liter_from_2026_10": 250,
        "yen_per_liter": 250,
        "note": "表の税率(21度未満は1kl当たり200,000円、21度から1度ごとに10,000円を加える)から計算した25度の額。表にそのまま載っている値ではない"
       }
      },
      "kind_order": [
       "beer",
       "chuhai",
       "sake",
       "wine",
       "shochu"
      ],
      "kinds_format": "unit_liters は入力の単位1つの量(リットル)。yen_per_liter は2026年の1リットル当たりの酒税で、(9月までの額 × 9 + 10月からの額 × 3)÷ 12。酒税は国税で、地方の分はない",
      "unit_note": "1合を180ml、ワインのボトル1本を750mlとした(このサイトで置いた換算)。350ml缶の額は財務省の資料の350ml換算と一致する(ビール63.35円と54.25円、チューハイ28円と35円)",
      "proration": "按分した。2026年10月1日に税率が変わる(ビールは1リットル181円から155円、チューハイは80円から100円)。清酒、ワイン、焼酎は変わらない",
      "status": "調査担当が2026-12-31に出典で確認した値(data/raw/taxes_research.json の status が confirmed)。改定後は財務省の表(令和8年10月1日現在)、改定前は国税庁「酒のしおり」の表。按分した額は計算値",
      "source": [
       "https://www.mof.go.jp/tax_policy/summary/consumption/d07_1.pdf",
       "https://www.mof.go.jp/tax_policy/summary/consumption/d07_0.pdf",
       "https://www.nta.go.jp/taxes/sake/shiori-gaikyo/shiori/2025/pdf/0011.pdf"
      ]
     },
     "gasoline": {
      "yen_per_liter": {
       "volatile_oil_tax": 24.3,
       "petroleum_and_coal_tax": 2.8,
       "local_volatile_oil_tax": 4.4
      },
      "yen_per_liter_format": "国の分は volatile_oil_tax(揮発油税)+ petroleum_and_coal_tax(石油石炭税。地球温暖化対策の上乗せ0.76円を含む)。地方の分は local_volatile_oil_tax(地方揮発油税)。地方揮発油税は国が集める税だが、全額が地方に譲与されるので、自治体に渡した額に入れる",
      "petroleum_and_coal_tax_note": "原油と輸入石油製品の段階でかかる税(1kl当たり2,800円)。ガソリン1リットルに、この額がそのままかかっているとみなす",
      "proration": "按分していない。旧暫定税率(1リットル25.1円)は2025年12月31日に廃止され、2026年は1年を通して同じ税率",
      "household_average_liters_per_year": 440,
      "household_average_note": "家計調査(2025年、二人以上の世帯、全国)の1世帯当たりの年間の購入数量 440.067 リットルを丸めた値。買わなかった世帯を含む平均。入力の説明に出すだけで、計算には使わない",
      "status": "調査担当が2026-12-31に出典で確認した値(data/raw/taxes_research.json の status が confirmed)。揮発油税と地方揮発油税は2025年12月31日からの税率、石油石炭税は令和8年度の税率",
      "source": [
       "https://www.mof.go.jp/tax_policy/summary/consumption/129.pdf",
       "https://www.nta.go.jp/law/tsutatsu/kobetsu/kansetsu/251205/index.htm",
       "https://www.e-stat.go.jp/stat-search/file-download?statInfId=000040409546&fileKind=0"
      ]
     },
     "car": {
      "classes": {
       "kei": {
        "label": "軽自動車(自家用の乗用、四輪)",
        "tax_label": "軽自動車税(種別割)",
        "annual_tax_yen": 10800,
        "assumed_weight": "kei"
       },
       "le_1000cc": {
        "label": "排気量1.0リットル以下",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 25000,
        "assumed_weight": "le_1.0t"
       },
       "1001_1500cc": {
        "label": "排気量1.5リットル以下(1.0リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 30500,
        "assumed_weight": "le_1.5t"
       },
       "1501_2000cc": {
        "label": "排気量2.0リットル以下(1.5リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 36000,
        "assumed_weight": "le_1.5t"
       },
       "2001_2500cc": {
        "label": "排気量2.5リットル以下(2.0リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 43500,
        "assumed_weight": "le_2.0t"
       },
       "2501_3000cc": {
        "label": "排気量3.0リットル以下(2.5リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 50000,
        "assumed_weight": "le_2.0t"
       },
       "3001_3500cc": {
        "label": "排気量3.5リットル以下(3.0リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 57000,
        "assumed_weight": "le_2.5t"
       },
       "3501_4000cc": {
        "label": "排気量4.0リットル以下(3.5リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 65500,
        "assumed_weight": "le_2.5t"
       },
       "4001_4500cc": {
        "label": "排気量4.5リットル以下(4.0リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 75500,
        "assumed_weight": "le_2.5t"
       },
       "4501_6000cc": {
        "label": "排気量6.0リットル以下(4.5リットル超)",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 87000,
        "assumed_weight": "le_2.5t"
       },
       "gt_6000cc": {
        "label": "排気量6.0リットル超",
        "tax_label": "自動車税(種別割)",
        "annual_tax_yen": 110000,
        "assumed_weight": "le_2.5t"
       }
      },
      "class_order": [
       "kei",
       "le_1000cc",
       "1001_1500cc",
       "1501_2000cc",
       "2001_2500cc",
       "2501_3000cc",
       "3001_3500cc",
       "3501_4000cc",
       "4001_4500cc",
       "4501_6000cc",
       "gt_6000cc"
      ],
      "classes_format": "annual_tax_yen は自動車税(種別割)または軽自動車税(種別割)の年額で、自治体に渡した額に入れる。assumed_weight は、自動車重量税の計算に使う車両重量の区分(このサイトで置いた仮定。排気量1.0リットル以下は1.0t以下、1.0リットル超2.0リットル以下は1.0t超1.5t以下、2.0リットル超3.0リットル以下は1.5t超2.0t以下、3.0リットル超は2.0t超2.5t以下)",
      "annual_tax_basis": "自家用の乗用車。2019年10月1日以後に初めて登録した車の標準税率。それより前に登録した車の税率(1.0リットル以下29,500円〜6.0リットル超111,000円)と、登録から13年を超えた車の重課は使わない。軽自動車は、2015年4月1日以後に初めて検査を受けた自家用の乗用の四輪車の額",
      "name_note": "環境性能割が2026年3月31日に廃止され、2026年4月1日から「自動車税種別割」は「自動車税」、「軽自動車税種別割」は「軽自動車税」に名前が変わった。項目名は、取得のときの税と区別するために「(種別割)」を付けている",
      "weight_tax": {
       "yen_per_year": {
        "le_1.0t": 8200,
        "le_1.5t": 12300,
        "le_2.0t": 16400,
        "le_2.5t": 20500,
        "kei": 3300
       },
       "labels": {
        "le_1.0t": "1.0t以下",
        "le_1.5t": "1.0t超1.5t以下",
        "le_2.0t": "1.5t超2.0t以下",
        "le_2.5t": "2.0t超2.5t以下",
        "kei": "軽自動車"
       },
       "yen_per_half_ton_per_year": 4100,
       "basis": "自家用の乗用車。エコカー減税の対象でなく、登録から13年未満の車の額。継続検査のときに払う2年分の半分を1年の額とする。国税で、国に渡した額に入れる(税収の1,000分の431は地方に譲与されるが、分けていない)",
       "proration": "按分していない。2026年5月1日からの税額表の額を1年分に使う。4月までの税額表は調査結果にない"
      },
      "environmental_performance_levy": "計上しない。2026年3月31日に廃止された。それより前の分も、車の購入額の入力がないので計算できない",
      "status": "調査担当が2026-12-31に出典で確認した値(data/raw/taxes_research.json の status が confirmed)。自動車税と軽自動車税は令和8年度、自動車重量税は2026年5月1日からの税額表",
      "source": [
       "https://www.mof.go.jp/tax_policy/summary/consumption/130.pdf",
       "https://www.mlit.go.jp/jidosha/content/001884517.pdf",
       "https://www.soumu.go.jp/main_sosiki/jichi_zeisei/czaisei/102384.html",
       "https://www.pref.saitama.lg.jp/b0216/jz-jizei/20191001-zeiritsuhyou.html",
       "https://www.tax.metro.tokyo.lg.jp/kazei/car_syu_qa.html",
       "https://web.pref.hyogo.lg.jp/kk22/2026jidousyazei.html"
      ]
     }
    },
    "childcare": {
     "note": "保育所に通った子どもへの公費の計算に使う、公定価格の基本分単価(docs/method.md の 13.7)。値は data/raw/childcare_school_research.json の items.childcare_official_price から写した",
     "fiscal_year": 2026,
     "basic_unit_price_monthly_yen": {
      "other": {
       "infant": 203660,
       "age_1_2": 122220,
       "age_3": 56080,
       "age_4_and_over": 47940
      },
      "tokyo_special_wards": {
       "infant": 237720,
       "age_1_2": 141720,
       "age_3": 65390,
       "age_4_and_over": 55790
      }
     },
     "basic_unit_price_format": "子ども1人当たりの月額(円)。保育所(保育認定)、保育標準時間認定、定員81〜90人の基本分単価。other は地域区分「その他地域」、tokyo_special_wards は「20/100地域」(東京都の特別区)。年齢区分は infant(乳児)、age_1_2(1・2歳児)、age_3(3歳児)、age_4_and_over(4歳以上児)",
     "age_classes": {
      "infant": [
       0,
       0
      ],
      "age_1_2": [
       1,
       2
      ],
      "age_3": [
       3,
       3
      ],
      "age_4_and_over": [
       4,
       5
      ]
     },
     "age_classes_format": "計算で使う満年齢の範囲 [初め, 終わり]。単価表は年度の初日の前日の満年齢で区分するが、計算では年度の区切りを使わず、その年に達する満年齢で近似する",
     "months_per_year": 12,
     "region_rule": "その年に住んでいた市区町村のコードが 131 で始まる(東京都の特別区)場合は tokyo_special_wards、それ以外(市区町村を選んでいない場合を含む)は other。ほかの地域区分(16/100地域など)は使わない",
     "limits": "基本分だけで、処遇改善等加算などの加算を含まないので、実際の給付額より少ない。0〜2歳の保護者の負担(保育料)を引いていない(全国の平均額を出典で確認できなかった)。3〜5歳の保育料は2019年10月から0円。過去の年にも令和8年度の単価を当てる。定員は81〜90人の額だけを使う(定員が小さいほど単価は高い)",
     "status": "調査担当が2026-12-31に出典で確認した値(data/raw/childcare_school_research.json の status が confirmed)。単価表のPDFから読み取った令和8年度の単価(令和8年こども家庭庁告示第9号、令和8年4月8日施行)。公定価格に占める基本分の割合と、年齢別の平均の給付額は未確認",
     "source": [
      "https://www.cfa.go.jp/assets/contents/node/basic_page/field_ref_resources/53ec92db-e390-44ea-bdb8-9c86b3d33fcf/fbbf58e5/20260409_policies_kokoseido_law_law_435.pdf",
      "https://www.cfa.go.jp/policies/kokoseido/law/law/"
     ],
     "source_titles": [
      "こども家庭庁 公定価格単価表 別表第2 保育所(令和8年こども家庭庁告示第9号)。20/100地域はPDFの1ページ、その他地域は36ページ、注は41ページ",
      "こども家庭庁 (子ども・子育て支援制度に関する)政省令(単価表の掲載ページ)"
     ]
    }
   },
   "assumptions": {
    "bonus_months": 2.6,
    "bonus_months_basis": "賃金構造基本統計調査(2023年、学歴計、年齢計)の年間賞与 ÷ きまって支給する現金給与額。賞与は年2回に等分して払われるとする"
   },
   "public": {
    "years": {
     "sna_fiscal_year": 2025,
     "local_detail_fiscal_year": 2022,
     "population_year": 2025
    },
    "population": 122972528,
    "central_common_total": 43858100000000,
    "central_common_per_capita": 356650,
    "local_common_per_capita_national": 584562,
    "pref": {
     "01000": {
      "name": "北海道",
      "index": 1.313,
      "common": 767512
     },
     "02000": {
      "name": "青森県",
      "index": 1.263,
      "common": 738308
     },
     "03000": {
      "name": "岩手県",
      "index": 1.3287,
      "common": 776701
     },
     "04000": {
      "name": "宮城県",
      "index": 1.0378,
      "common": 606669
     },
     "05000": {
      "name": "秋田県",
      "index": 1.3126,
      "common": 767286
     },
     "06000": {
      "name": "山形県",
      "index": 1.2783,
      "common": 747272
     },
     "07000": {
      "name": "福島県",
      "index": 1.3406,
      "common": 783635
     },
     "08000": {
      "name": "茨城県",
      "index": 0.9242,
      "common": 540257
     },
     "09000": {
      "name": "栃木県",
      "index": 0.9692,
      "common": 566529
     },
     "10000": {
      "name": "群馬県",
      "index": 0.9476,
      "common": 553957
     },
     "11000": {
      "name": "埼玉県",
      "index": 0.6931,
      "common": 405179
     },
     "12000": {
      "name": "千葉県",
      "index": 0.7579,
      "common": 443064
     },
     "13000": {
      "name": "東京都",
      "index": 1.0834,
      "common": 633335
     },
     "14000": {
      "name": "神奈川県",
      "index": 0.7314,
      "common": 427560
     },
     "15000": {
      "name": "新潟県",
      "index": 1.1107,
      "common": 649290
     },
     "16000": {
      "name": "富山県",
      "index": 1.0791,
      "common": 630798
     },
     "17000": {
      "name": "石川県",
      "index": 1.0993,
      "common": 642637
     },
     "18000": {
      "name": "福井県",
      "index": 1.2871,
      "common": 752403
     },
     "19000": {
      "name": "山梨県",
      "index": 1.2909,
      "common": 754601
     },
     "20000": {
      "name": "長野県",
      "index": 1.1264,
      "common": 658479
     },
     "21000": {
      "name": "岐阜県",
      "index": 0.9739,
      "common": 569291
     },
     "22000": {
      "name": "静岡県",
      "index": 0.8341,
      "common": 487602
     },
     "23000": {
      "name": "愛知県",
      "index": 0.8315,
      "common": 486079
     },
     "24000": {
      "name": "三重県",
      "index": 0.9402,
      "common": 549616
     },
     "25000": {
      "name": "滋賀県",
      "index": 0.9325,
      "common": 545106
     },
     "26000": {
      "name": "京都府",
      "index": 1.0194,
      "common": 595901
     },
     "27000": {
      "name": "大阪府",
      "index": 0.9508,
      "common": 555817
     },
     "28000": {
      "name": "兵庫県",
      "index": 0.9825,
      "common": 574309
     },
     "29000": {
      "name": "奈良県",
      "index": 0.9193,
      "common": 537382
     },
     "30000": {
      "name": "和歌山県",
      "index": 1.2797,
      "common": 748062
     },
     "31000": {
      "name": "鳥取県",
      "index": 1.3514,
      "common": 789949
     },
     "32000": {
      "name": "島根県",
      "index": 1.5408,
      "common": 900673
     },
     "33000": {
      "name": "岡山県",
      "index": 0.9545,
      "common": 557960
     },
     "34000": {
      "name": "広島県",
      "index": 0.9729,
      "common": 568727
     },
     "35000": {
      "name": "山口県",
      "index": 1.0822,
      "common": 632602
     },
     "36000": {
      "name": "徳島県",
      "index": 1.2959,
      "common": 757533
     },
     "37000": {
      "name": "香川県",
      "index": 1.0261,
      "common": 599791
     },
     "38000": {
      "name": "愛媛県",
      "index": 1.053,
      "common": 615520
     },
     "39000": {
      "name": "高知県",
      "index": 1.4027,
      "common": 819942
     },
     "40000": {
      "name": "福岡県",
      "index": 1.0083,
      "common": 589418
     },
     "41000": {
      "name": "佐賀県",
      "index": 1.3665,
      "common": 798801
     },
     "42000": {
      "name": "長崎県",
      "index": 1.2325,
      "common": 720493
     },
     "43000": {
      "name": "熊本県",
      "index": 1.1876,
      "common": 694222
     },
     "44000": {
      "name": "大分県",
      "index": 1.1698,
      "common": 683792
     },
     "45000": {
      "name": "宮崎県",
      "index": 1.2626,
      "common": 738083
     },
     "46000": {
      "name": "鹿児島県",
      "index": 1.2245,
      "common": 715814
     },
     "47000": {
      "name": "沖縄県",
      "index": 1.2192,
      "common": 712713
     }
    },
    "school": {
     "elementary": 1005551,
     "junior_high": 1161618,
     "high": 1322148
    },
    "university": {
     "national": 1801865,
     "private": 131708
    },
    "consumption_propensity": 0.65,
    "consumption_propensity_year": 2025
   },
   "labor": {
    "years": [
     2021,
     2022,
     2023,
     2024,
     2025
    ],
    "sizes": {
     "26": "全規模",
     "25": "10億円以上",
     "24": "1億円以上 - 10億円未満",
     "21": "5千万円以上 - 1億円未満",
     "18": "1千万円以上 - 5千万円未満",
     "16": "1千万円未満"
    },
    "size_order": [
     "26",
     "25",
     "24",
     "21",
     "18",
     "16"
    ],
    "industry_order": [
     "104",
     "108",
     "109",
     "110",
     "112",
     "113",
     "114",
     "115",
     "116",
     "117",
     "118",
     "119",
     "120",
     "154",
     "121",
     "124",
     "122",
     "145",
     "146",
     "123",
     "125",
     "126",
     "144",
     "105",
     "101",
     "103",
     "106",
     "107",
     "135",
     "136",
     "142",
     "134",
     "131",
     "132",
     "133",
     "129",
     "127",
     "128",
     "155",
     "130",
     "149",
     "150",
     "151",
     "137",
     "156",
     "139",
     "148",
     "157",
     "140",
     "141",
     "161",
     "138",
     "158",
     "159",
     "153",
     "152",
     "160",
     "143"
    ],
    "industries": {
     "104": {
      "name": "全産業（除く金融保険業）",
      "by_size": {
       "26": 0.7207,
       "25": 0.5371,
       "24": 0.705,
       "21": 0.7999,
       "18": 0.8471,
       "16": 0.9097
      }
     },
     "108": {
      "name": "製造業",
      "by_size": {
       "26": 0.6981,
       "25": 0.6054,
       "24": 0.699,
       "21": 0.7893,
       "18": 0.872,
       "16": 0.9351
      }
     },
     "109": {
      "name": "食料品製造業",
      "by_size": {
       "26": 0.7715,
       "25": 0.6671,
       "24": 0.735,
       "21": 0.8358,
       "18": 0.8671,
       "16": 0.9549
      }
     },
     "110": {
      "name": "繊維工業",
      "by_size": {
       "26": 0.8677,
       "25": 0.7375,
       "24": 0.829,
       "21": 0.8688,
       "18": 0.9914,
       "16": 0.8855
      }
     },
     "112": {
      "name": "木材・木製品製造業",
      "by_size": {
       "26": 0.7867,
       "25": 0.8531,
       "24": 0.5364,
       "21": 0.793,
       "18": 0.8546,
       "16": 0.9151
      }
     },
     "113": {
      "name": "パルプ・紙・紙加工品製造業",
      "by_size": {
       "26": 0.7844,
       "25": 0.6951,
       "24": 0.6819,
       "21": 0.7663,
       "18": 0.9647,
       "16": 0.9733
      }
     },
     "114": {
      "name": "印刷・同関連業",
      "by_size": {
       "26": 0.917,
       "25": 0.8973,
       "24": 0.8507,
       "21": 0.9452,
       "18": 0.9484,
       "16": 0.9215
      }
     },
     "115": {
      "name": "化学工業",
      "by_size": {
       "26": 0.5536,
       "25": 0.4928,
       "24": 0.573,
       "21": 0.7418,
       "18": 0.8571,
       "16": 0.9026
      }
     },
     "116": {
      "name": "石油製品・石炭製品製造業",
      "by_size": {
       "26": 0.4409,
       "25": 0.4241,
       "24": 0.333,
       "21": 0.6603,
       "18": 0.7325,
       "16": 0.9069
      }
     },
     "117": {
      "name": "窯業・土石製品製造業",
      "by_size": {
       "26": 0.7046,
       "25": 0.6106,
       "24": 0.6263,
       "21": 0.7882,
       "18": 0.8273,
       "16": 1.0212
      }
     },
     "118": {
      "name": "鉄鋼業",
      "by_size": {
       "26": 0.6263,
       "25": 0.5421,
       "24": 0.6994,
       "21": 0.8014,
       "18": 0.7944,
       "16": 0.8878
      }
     },
     "119": {
      "name": "非鉄金属製造業",
      "by_size": {
       "26": 0.6143,
       "25": 0.5541,
       "24": 0.6383,
       "21": 0.7988,
       "18": 0.7602,
       "16": 1.0032
      }
     },
     "120": {
      "name": "金属製品製造業",
      "by_size": {
       "26": 0.8211,
       "25": 0.7949,
       "24": 0.6929,
       "21": 0.7803,
       "18": 0.8656,
       "16": 0.929
      }
     },
     "154": {
      "name": "はん用機械器具製造業",
      "by_size": {
       "26": 0.7206,
       "25": 0.6813,
       "24": 0.6335,
       "21": 0.7631,
       "18": 0.8114,
       "16": 0.898
      }
     },
     "121": {
      "name": "生産用機械器具製造業",
      "by_size": {
       "26": 0.6647,
       "25": 0.5618,
       "24": 0.6633,
       "21": 0.7868,
       "18": 0.9053,
       "16": 0.9169
      }
     },
     "124": {
      "name": "業務用機械器具製造業",
      "by_size": {
       "26": 0.6716,
       "25": 0.6038,
       "24": 0.7221,
       "21": 0.7238,
       "18": 0.8129,
       "16": 0.9042
      }
     },
     "122": {
      "name": "電気機械器具製造業",
      "by_size": {
       "26": 0.6964,
       "25": 0.6147,
       "24": 0.835,
       "21": 0.8178,
       "18": 0.8369,
       "16": 0.9223
      }
     },
     "145": {
      "name": "情報通信機械器具製造業",
      "by_size": {
       "26": 0.6668,
       "25": 0.5945,
       "24": 0.7151,
       "21": 0.7763,
       "18": 0.8974,
       "16": 0.9449
      }
     },
     "146": {
      "name": "輸送用機械器具製造業(集約)",
      "by_size": {
       "26": 0.7113,
       "25": 0.6726,
       "24": 0.7722,
       "21": 0.8053,
       "18": 0.8656,
       "16": 0.9749
      }
     },
     "123": {
      "name": "自動車・同附属品製造業",
      "by_size": {
       "26": 0.7041,
       "25": 0.6697,
       "24": 0.7805,
       "21": 0.8038,
       "18": 0.8618,
       "16": 1.0302
      }
     },
     "125": {
      "name": "その他の輸送用機械器具製造業",
      "by_size": {
       "26": 0.7768,
       "25": 0.7157,
       "24": 0.7347,
       "21": 0.8124,
       "18": 0.8817,
       "16": 0.9249
      }
     },
     "126": {
      "name": "その他の製造業",
      "by_size": {
       "26": 0.7247,
       "25": 0.5558,
       "24": 0.6919,
       "21": 0.7415,
       "18": 0.8747,
       "16": 0.9433
      }
     },
     "144": {
      "name": "非製造業",
      "by_size": {
       "26": 0.7291,
       "25": 0.4867,
       "24": 0.707,
       "21": 0.8031,
       "18": 0.8415,
       "16": 0.907
      }
     },
     "105": {
      "name": "農林水産業(集約)",
      "by_size": {
       "26": 1.0884,
       "25": 0.6866,
       "24": 0.8317,
       "21": 1.0804,
       "18": 1.0436,
       "16": 1.193
      }
     },
     "101": {
      "name": "農業、林業",
      "by_size": {
       "26": 1.1165,
       "25": 0.7151,
       "24": 0.9069,
       "21": 1.0689,
       "18": 1.0092,
       "16": 1.266
      }
     },
     "103": {
      "name": "漁業",
      "by_size": {
       "26": 0.999,
       "25": null,
       "24": 0.657,
       "21": 1.1223,
       "18": 1.1828,
       "16": 0.9909
      }
     },
     "106": {
      "name": "鉱業、採石業、砂利採取業",
      "by_size": {
       "26": 0.2846,
       "25": 0.095,
       "24": 0.4453,
       "21": 0.7743,
       "18": 0.8649,
       "16": 1.0247
      }
     },
     "107": {
      "name": "建設業",
      "by_size": {
       "26": 0.7602,
       "25": 0.6506,
       "24": 0.6395,
       "21": 0.7099,
       "18": 0.7789,
       "16": 0.8863
      }
     },
     "135": {
      "name": "電気業",
      "by_size": {
       "26": 0.3925,
       "25": 0.4147,
       "24": 0.1917,
       "21": 0.1959,
       "18": 0.2033,
       "16": 0.4269
      }
     },
     "136": {
      "name": "ガス・熱供給・水道業",
      "by_size": {
       "26": 0.4831,
       "25": 0.4068,
       "24": 0.5925,
       "21": 0.7696,
       "18": 0.8087,
       "16": 0.7544
      }
     },
     "142": {
      "name": "情報通信業",
      "by_size": {
       "26": 0.6665,
       "25": 0.4231,
       "24": 0.7502,
       "21": 1.02,
       "18": 0.9347,
       "16": 1.0196
      }
     },
     "134": {
      "name": "運輸業、郵便業(集約)",
      "by_size": {
       "26": 0.8188,
       "25": 0.6563,
       "24": 0.8271,
       "21": 0.8726,
       "18": 0.9122,
       "16": 0.9897
      }
     },
     "131": {
      "name": "陸運業",
      "by_size": {
       "26": 0.8351,
       "25": 0.6735,
       "24": 0.8349,
       "21": 0.9097,
       "18": 0.9136,
       "16": 0.994
      }
     },
     "132": {
      "name": "水運業",
      "by_size": {
       "26": 0.6217,
       "25": 0.3601,
       "24": 0.6062,
       "21": 0.7065,
       "18": 1.0628,
       "16": 0.9536
      }
     },
     "133": {
      "name": "その他の運輸業",
      "by_size": {
       "26": 0.8052,
       "25": 0.7003,
       "24": 0.857,
       "21": 0.7917,
       "18": 0.8724,
       "16": 0.9588
      }
     },
     "129": {
      "name": "卸売業・小売業(集約)",
      "by_size": {
       "26": 0.7535,
       "25": 0.6179,
       "24": 0.6804,
       "21": 0.7793,
       "18": 0.8056,
       "16": 0.9175
      }
     },
     "127": {
      "name": "卸売業",
      "by_size": {
       "26": 0.7108,
       "25": 0.6374,
       "24": 0.6276,
       "21": 0.6992,
       "18": 0.7683,
       "16": 0.8542
      }
     },
     "128": {
      "name": "小売業",
      "by_size": {
       "26": 0.7946,
       "25": 0.6023,
       "24": 0.7349,
       "21": 0.8518,
       "18": 0.8598,
       "16": 0.9457
      }
     },
     "155": {
      "name": "不動産業、物品賃貸業(集約)",
      "by_size": {
       "26": 0.4698,
       "25": 0.2885,
       "24": 0.474,
       "21": 0.5396,
       "18": 0.5531,
       "16": 0.5945
      }
     },
     "130": {
      "name": "不動産業",
      "by_size": {
       "26": 0.4544,
       "25": 0.2621,
       "24": 0.4711,
       "21": 0.5128,
       "18": 0.5225,
       "16": 0.5672
      }
     },
     "149": {
      "name": "物品賃貸業(集約)",
      "by_size": {
       "26": 0.5579,
       "25": 0.3831,
       "24": 0.4908,
       "21": 0.6409,
       "18": 0.7186,
       "16": null
      }
     },
     "150": {
      "name": "リース業",
      "by_size": {
       "26": 0.5435,
       "25": 0.3759,
       "24": 0.4773,
       "21": 0.6338,
       "18": 0.7294,
       "16": null
      }
     },
     "151": {
      "name": "その他の物品賃貸業",
      "by_size": {
       "26": 0.5983,
       "25": 0.4526,
       "24": 0.5088,
       "21": 0.6533,
       "18": 0.691,
       "16": 0.9067
      }
     },
     "137": {
      "name": "サービス業(集約)",
      "by_size": {
       "26": 0.7734,
       "25": 0.3978,
       "24": 0.7802,
       "21": 0.8657,
       "18": 0.9305,
       "16": 0.9496
      }
     },
     "156": {
      "name": "宿泊業、飲食サービス業(集約)",
      "by_size": {
       "26": 1.027,
       "25": 0.8489,
       "24": 0.9067,
       "21": 0.9402,
       "18": 1.0893,
       "16": 1.169
      }
     },
     "139": {
      "name": "宿泊業",
      "by_size": {
       "26": 0.8919,
       "25": 0.7904,
       "24": 0.8538,
       "21": 0.7991,
       "18": 1.0383,
       "16": 0.8122
      }
     },
     "148": {
      "name": "飲食サービス業",
      "by_size": {
       "26": 1.0765,
       "25": 0.8588,
       "24": 0.9425,
       "21": 1.0164,
       "18": 1.1077,
       "16": 1.2451
      }
     },
     "157": {
      "name": "生活関連サービス業、娯楽業(集約)",
      "by_size": {
       "26": 0.8789,
       "25": 0.6088,
       "24": 0.7596,
       "21": 0.8187,
       "18": 0.8984,
       "16": 1.0015
      }
     },
     "140": {
      "name": "生活関連サービス業",
      "by_size": {
       "26": 0.9401,
       "25": 0.7488,
       "24": 0.8117,
       "21": 0.8926,
       "18": 0.9476,
       "16": 0.9945
      }
     },
     "141": {
      "name": "娯楽業",
      "by_size": {
       "26": 0.7571,
       "25": 0.5765,
       "24": 0.6752,
       "21": 0.7529,
       "18": 0.8288,
       "16": 1.0878
      }
     },
     "161": {
      "name": "学術研究、専門・技術サービス業(集約)",
      "by_size": {
       "26": 0.546,
       "25": 0.1452,
       "24": 0.6755,
       "21": 0.8551,
       "18": 0.9134,
       "16": 0.891
      }
     },
     "138": {
      "name": "広告業",
      "by_size": {
       "26": 0.8126,
       "25": 0.652,
       "24": 0.7226,
       "21": 0.8103,
       "18": 0.949,
       "16": 0.9423
      }
     },
     "158": {
      "name": "純粋持株会社",
      "by_size": {
       "26": 0.1078,
       "25": 0.0859,
       "24": 0.2778,
       "21": 0.4815,
       "18": 0.5673,
       "16": 0.3308
      }
     },
     "159": {
      "name": "その他の学術研究、専門・技術サービス業",
      "by_size": {
       "26": 0.8731,
       "25": 0.7874,
       "24": 0.7524,
       "21": 0.8966,
       "18": 0.9171,
       "16": 0.8964
      }
     },
     "153": {
      "name": "教育、学習支援業",
      "by_size": {
       "26": 0.8658,
       "25": 0.7258,
       "24": 0.8146,
       "21": 0.8379,
       "18": 0.8674,
       "16": 0.995
      }
     },
     "152": {
      "name": "医療、福祉業",
      "by_size": {
       "26": 0.8997,
       "25": 0.8386,
       "24": 0.8506,
       "21": 0.9008,
       "18": 0.9363,
       "16": 0.9045
      }
     },
     "160": {
      "name": "職業紹介・労働者派遣業",
      "by_size": {
       "26": 0.8946,
       "25": 0.8796,
       "24": 0.8028,
       "21": 0.9362,
       "18": 0.9439,
       "16": 0.9384
      }
     },
     "143": {
      "name": "その他のサービス業",
      "by_size": {
       "26": 0.8373,
       "25": 0.8024,
       "24": 0.803,
       "21": 0.8129,
       "18": 0.8824,
       "16": 0.8644
      }
     }
    },
    "finance": 0.4584
   },
   "wage": {
    "year": 2023,
    "income": {
     "学歴計": {
      "～19歳": 2620700,
      "20～24歳": 3351300,
      "25～29歳": 4140700,
      "30～34歳": 4634900,
      "35～39歳": 5129700,
      "40～44歳": 5475700,
      "45～49歳": 5748200,
      "50～54歳": 5986700,
      "55～59歳": 6052700,
      "60～64歳": 4616400,
      "65～69歳": 3777200,
      "70歳～": 3461100
     },
     "中学": {
      "～19歳": 2433700,
      "20～24歳": 3120600,
      "25～29歳": 3740300,
      "30～34歳": 3848600,
      "35～39歳": 4348700,
      "40～44歳": 4393000,
      "45～49歳": 4567200,
      "50～54歳": 4994100,
      "55～59歳": 4838300,
      "60～64歳": 3777900,
      "65～69歳": 3268000,
      "70歳～": 2927900
     },
     "高校": {
      "～19歳": 2640000,
      "20～24歳": 3429600,
      "25～29歳": 3802300,
      "30～34歳": 4193700,
      "35～39歳": 4456800,
      "40～44歳": 4735600,
      "45～49歳": 5009700,
      "50～54歳": 5135900,
      "55～59歳": 5165400,
      "60～64歳": 4006400,
      "65～69歳": 3290700,
      "70歳～": 3061500
     },
     "専門学校": {
      "～19歳": null,
      "20～24歳": 3197400,
      "25～29歳": 3854900,
      "30～34歳": 4193900,
      "35～39歳": 4523100,
      "40～44歳": 4830700,
      "45～49歳": 5279900,
      "50～54歳": 5459600,
      "55～59歳": 5518400,
      "60～64歳": 4215000,
      "65～69歳": 3800700,
      "70歳～": 3408200
     },
     "高専・短大": {
      "～19歳": null,
      "20～24歳": 3309300,
      "25～29歳": 3921500,
      "30～34歳": 4147700,
      "35～39歳": 4580100,
      "40～44歳": 4899200,
      "45～49歳": 5098600,
      "50～54歳": 5557500,
      "55～59歳": 5486700,
      "60～64歳": 4387500,
      "65～69歳": 3779500,
      "70歳～": 3837700
     },
     "大学": {
      "～19歳": null,
      "20～24歳": 3472600,
      "25～29歳": 4478100,
      "30～34歳": 5086600,
      "35～39歳": 5912900,
      "40～44歳": 6471800,
      "45～49歳": 7076100,
      "50～54歳": 7766900,
      "55～59歳": 8165600,
      "60～64歳": 5875000,
      "65～69歳": 5149900,
      "70歳～": 5041200
     },
     "大学院": {
      "～19歳": null,
      "20～24歳": 3421800,
      "25～29歳": 5093800,
      "30～34歳": 6329700,
      "35～39歳": 7601800,
      "40～44歳": 8591900,
      "45～49歳": 9481700,
      "50～54歳": 10271100,
      "55～59歳": 10846000,
      "60～64歳": 10110200,
      "65～69歳": 9156600,
      "70歳～": 10747800
     }
    }
   },
   "place": {
    "road_unit": 1861.2,
    "road_year": 2023,
    "road_national_m_per_person": 8.23,
    "national_unit": 42880.6,
    "national_avg": 19135,
    "pref_unit": 14164.4,
    "pref_avg": 14604,
    "sewer_unit": 1220.0,
    "sewer_cost": 61000,
    "sewer_years": 50,
    "septic_cost": 837000,
    "septic_public_share": 0.4,
    "pipe_unit": 1075.0,
    "pipe_cost": 43000,
    "pipe_years": 40,
    "power_unit": 20000,
    "power_per_km": 20000000,
    "radius_m": 2000,
    "step_m": 10
   },
   "allocation": {
    "functions_year": 2024,
    "functions": [
     {
      "key": "pension",
      "label": "老齢(現金の給付。年金など)",
      "target": "特定の人",
      "future": "つながらない",
      "share": 0.193397,
      "shared_share": 0.0
     },
     {
      "key": "medical_u75",
      "label": "医療(75歳未満)",
      "target": "特定の人",
      "future": "分けられない",
      "share": 0.100236,
      "shared_share": 0.001495
     },
     {
      "key": "medical_75",
      "label": "医療(75歳以上)",
      "target": "特定の人",
      "future": "つながらない",
      "share": 0.066325,
      "shared_share": 0.000989
     },
     {
      "key": "old_age_service",
      "label": "老齢(現物の給付など)",
      "target": "特定の人",
      "future": "つながらない",
      "share": 0.055566,
      "shared_share": 0.015182
     },
     {
      "key": "transport",
      "label": "運輸(道路など)",
      "target": "特定の地域や産業",
      "future": "分けられない",
      "share": 0.051102,
      "shared_share": 0.122113
     },
     {
      "key": "family",
      "label": "家庭、児童",
      "target": "特定の人",
      "future": "つながる",
      "share": 0.04954,
      "shared_share": 0.04345
     },
     {
      "key": "administration",
      "label": "一般行政など",
      "target": "全員",
      "future": "分けられない",
      "share": 0.046573,
      "shared_share": 0.111289
     },
     {
      "key": "school",
      "label": "学校教育(就学前から高校まで)",
      "target": "特定の人",
      "future": "つながる",
      "share": 0.041125,
      "shared_share": 0.013271
     },
     {
      "key": "other_economy",
      "label": "その他の産業と経済",
      "target": "特定の地域や産業",
      "future": "分けられない",
      "share": 0.038328,
      "shared_share": 0.091587
     },
     {
      "key": "defense",
      "label": "防衛",
      "target": "全員",
      "future": "分けられない",
      "share": 0.036106,
      "shared_share": 0.086278
     },
     {
      "key": "interest",
      "label": "国債などの利子の支払い",
      "target": "全員",
      "future": "分けられない",
      "share": 0.035944,
      "shared_share": 0.085891
     },
     {
      "key": "survivors",
      "label": "遺族",
      "target": "特定の人",
      "future": "分けられない",
      "share": 0.031691,
      "shared_share": 0.001577
     },
     {
      "key": "order",
      "label": "警察、消防、裁判所、刑務所",
      "target": "全員",
      "future": "分けられない",
      "share": 0.030298,
      "shared_share": 0.072398
     },
     {
      "key": "environment",
      "label": "廃棄物、下水、環境",
      "target": "特定の地域や産業",
      "future": "分けられない",
      "share": 0.029558,
      "shared_share": 0.07063
     },
     {
      "key": "agriculture",
      "label": "農林水産業",
      "target": "特定の地域や産業",
      "future": "分けられない",
      "share": 0.025316,
      "shared_share": 0.060495
     },
     {
      "key": "disability",
      "label": "傷病、障害",
      "target": "特定の人",
      "future": "分けられない",
      "share": 0.022836,
      "shared_share": 0.003706
     },
     {
      "key": "other_education",
      "label": "その他の教育",
      "target": "特定の人",
      "future": "つながる",
      "share": 0.019592,
      "shared_share": 0.03019
     },
     {
      "key": "housing",
      "label": "住宅、地域開発、上水道",
      "target": "特定の地域や産業",
      "future": "分けられない",
      "share": 0.01939,
      "shared_share": 0.046335
     },
     {
      "key": "research",
      "label": "研究開発",
      "target": "全員",
      "future": "つながる",
      "share": 0.018211,
      "shared_share": 0.043516
     },
     {
      "key": "public_health",
      "label": "公衆衛生など",
      "target": "全員",
      "future": "分けられない",
      "share": 0.016854,
      "shared_share": 0.021075
     },
     {
      "key": "energy",
      "label": "燃料、エネルギー",
      "target": "特定の地域や産業",
      "future": "分けられない",
      "share": 0.015475,
      "shared_share": 0.036978
     },
     {
      "key": "welfare",
      "label": "生活保護など",
      "target": "特定の人",
      "future": "分けられない",
      "share": 0.012721,
      "shared_share": 0.000421
     },
     {
      "key": "higher_education",
      "label": "高等教育",
      "target": "特定の人",
      "future": "つながる",
      "share": 0.011553,
      "shared_share": 0.011653
     },
     {
      "key": "culture",
      "label": "娯楽、文化",
      "target": "特定の人",
      "future": "分けられない",
      "share": 0.010561,
      "shared_share": 0.008456
     },
     {
      "key": "other_social",
      "label": "その他の社会保護",
      "target": "特定の人",
      "future": "分けられない",
      "share": 0.010205,
      "shared_share": 0.007228
     },
     {
      "key": "unemployment",
      "label": "失業",
      "target": "特定の人",
      "future": "分けられない",
      "share": 0.006447,
      "shared_share": 0.001728
     },
     {
      "key": "aid",
      "label": "対外経済援助",
      "target": "国外",
      "future": "分けられない",
      "share": 0.005051,
      "shared_share": 0.01207
     }
    ],
    "common_all_share": 0.420447,
    "work_income_per_capita": 2350908,
    "work_income_year": 2025
   },
   "medical": {
    "year": 2023,
    "by_age": {
     "0～4歳": {
      "per_capita": 290900,
      "share": 0.7434,
      "benefit": 216254
     },
     "5～9歳": {
      "per_capita": 171000,
      "share": 0.7434,
      "benefit": 127121
     },
     "10～14歳": {
      "per_capita": 143400,
      "share": 0.7434,
      "benefit": 106603
     },
     "15～19歳": {
      "per_capita": 120700,
      "share": 0.7434,
      "benefit": 89728
     },
     "20～24歳": {
      "per_capita": 106200,
      "share": 0.7434,
      "benefit": 78949
     },
     "25～29歳": {
      "per_capita": 128500,
      "share": 0.7434,
      "benefit": 95526
     },
     "30～34歳": {
      "per_capita": 156700,
      "share": 0.7434,
      "benefit": 116490
     },
     "35～39歳": {
      "per_capita": 173000,
      "share": 0.7434,
      "benefit": 128608
     },
     "40～44歳": {
      "per_capita": 188700,
      "share": 0.7434,
      "benefit": 140279
     },
     "45～49歳": {
      "per_capita": 219200,
      "share": 0.7434,
      "benefit": 162952
     },
     "50～54歳": {
      "per_capita": 270600,
      "share": 0.7434,
      "benefit": 201163
     },
     "55～59歳": {
      "per_capita": 338000,
      "share": 0.7434,
      "benefit": 251268
     },
     "60～64歳": {
      "per_capita": 425200,
      "share": 0.7434,
      "benefit": 316092
     },
     "65～69歳": {
      "per_capita": 530600,
      "share": 0.7434,
      "benefit": 394446
     },
     "70～74歳": {
      "per_capita": 662400,
      "share": 0.7434,
      "benefit": 492426
     },
     "75～79歳": {
      "per_capita": 799700,
      "share": 0.8985,
      "benefit": 718562
     },
     "80～84歳": {
      "per_capita": 949500,
      "share": 0.8985,
      "benefit": 853163
     },
     "85～89歳": {
      "per_capita": 1082900,
      "share": 0.8985,
      "benefit": 973028
     },
     "90歳以上": {
      "per_capita": 1196800,
      "share": 0.8985,
      "benefit": 1075371
     }
    }
   }
  };
})(typeof window !== 'undefined' ? window : globalThis);
