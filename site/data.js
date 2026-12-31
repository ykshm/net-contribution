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
      "standard": 0.588,
      "reduced": 0.2201,
      "non_taxable": 0.1919
     },
     "assumed_spending_shares_status": "家計調査(2025年)の、二人以上の世帯のうち勤労者世帯の平均の支出の内訳から求めた値。data/consumption.json の base.shares を写した。消費の割合を全員同じ値にする場合と、年収の階級ごとの値(site/consumption.js)がない環境で使う",
     "source": [
      "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shohi/6303.htm"
     ],
     "assumed_spending_shares_source": [
      {
       "title": "総務省統計局「家計調査 家計収支編」2025年 第4-2表 年間収入階級別1世帯当たり支出金額,購入数量及び平均価格(勤労)",
       "url": "https://www.e-stat.go.jp/stat-search/file-download?statInfId=000040409547&fileKind=0"
      }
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
     ],
     "not_working_ages": [
      65,
      74
     ],
     "not_working_with_income_ages": [
      60,
      64
     ],
     "not_working_note": "働いていない年(会社員と公務員の年収が0の年を含む)の国民健康保険。not_working_ages の年齢の年は、所得が0でも計上する(均等割だけになる)。not_working_with_income_ages の年齢の年は、所得(公的年金等の雑所得)がある場合だけ計上する。59歳以下の働いていない年には計上しない。本人が保険料を入力した年と、所得を申告していない場合には計上しない"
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
     ],
     "claim_age": {
      "note": "これからの年の見込み(docs/method.md の 3.9)で、年金を受け取り始める年齢と、繰上げ、繰下げの率に使う。値は、調査担当の確認結果(verify_and_lifetable.json の 10_pension_start_age_and_adjustment。status は confirmed)から写した",
      "standard": 65,
      "min": 60,
      "max": 75,
      "early_reduction_per_month": 0.004,
      "early_condition": "1962(昭和37)年4月2日以降生まれ",
      "deferral_increase_per_month": 0.007,
      "deferral_max_months": 120,
      "effective": "繰上げ0.4%、繰下げの上限75歳は2022年4月から",
      "status": "調査担当が2026-12-31に出典で確認した値",
      "source": [
       {
        "title": "日本年金機構「年金の繰上げ受給」",
        "url": "https://www.nenkin.go.jp/service/jukyu/roureinenkin/kuriage-kurisage/20140421-01.html"
       },
       {
        "title": "日本年金機構「年金の繰下げ受給」",
        "url": "https://www.nenkin.go.jp/service/jukyu/roureinenkin/kuriage-kurisage/20140421-02.html"
       }
      ]
     },
     "working_pension": {
      "note": "在職老齢年金(厚生年金に入って働きながら老齢厚生年金を受ける人の、支給停止)。これからの年の見込みで使う。値は、同じ確認結果から写した",
      "fiscal_year": 2026,
      "threshold_monthly_yen": 650000,
      "stop_share_of_excess": 0.5,
      "max_insured_age": 69,
      "max_insured_age_note": "計算では、厚生年金に入る69歳までの年にだけ当てる(70歳以上で働く人の支給停止は入れていない)",
      "formula": "基本月額(老齢厚生年金の報酬比例部分の月額。加給年金額は除く)+ 総報酬月額相当額(標準報酬月額 + 直近1年の標準賞与額の合計 ÷ 12)が基準額を超えるとき、超えた額の2分の1を支給停止。支給される月額 = 基本月額 −(基本月額 + 総報酬月額相当額 − 基準額)÷ 2",
      "scope": "60歳以上で厚生年金保険に加入しながら老齢厚生年金を受ける人。老齢基礎年金は対象外",
      "status": "調査担当が2026-12-31に出典で確認した値",
      "source": [
       {
        "title": "日本年金機構「在職老齢年金制度が改正されました」",
        "url": "https://www.nenkin.go.jp/tokusetsu/zairoukaisei.html"
       }
      ]
     },
     "financial_projection": {
      "note": "令和6(2024)年財政検証の所得代替率の見通し。計算には使わない。これからの年の見込みの注記に出す。値は、同じファイルの 11_zaisei_kensho_2024(status は confirmed)から写した",
      "definition": "所得代替率 =(夫婦2人の基礎年金 + 夫の厚生年金)÷ 現役男子の平均手取り収入額。65歳で受け取り始める時点の値(モデル年金)",
      "base_fiscal_year": 2024,
      "replacement_rate": 0.612,
      "cases": [
       {
        "case": "過去30年投影ケース",
        "final_replacement_rate": 0.504,
        "adjustment_end_fiscal_year": 2057
       },
       {
        "case": "成長型経済移行・継続ケース",
        "final_replacement_rate": 0.576,
        "adjustment_end_fiscal_year": 2037
       }
      ],
      "status": "調査担当が2026-12-31に出典で確認した値",
      "source": [
       {
        "title": "厚生労働省「令和6(2024)年財政検証結果の概要」(第16回社会保障審議会年金部会 資料2-1、2024年7月3日)",
        "url": "https://www.mhlw.go.jp/content/001270530.pdf"
       },
       {
        "title": "厚生労働省「令和6(2024)年財政検証関連資料」(同 資料4-1)",
        "url": "https://www.mhlw.go.jp/content/001299208.pdf"
       }
      ]
     }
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
     "note": "たばこ、酒、ガソリン、自動車にかかる税(docs/method.md の 5.5)。2026年の額で、単位は円。過去の年にも同じ額を当てる。2026年の途中で税率が変わるものは、月数で按分した額を入れる。値は data/raw/taxes_research.json から写した",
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
     "note": "保育所に通った子どもへの公費の計算に使う、公定価格の基本分単価(docs/method.md の 9.4)。値は data/raw/childcare_school_research.json の items.childcare_official_price から写した",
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
    },
    "public_pension_deduction": {
     "note": "公的年金等に係る雑所得の速算表。年金の受給額を入力した年の所得税と住民税の計算に使う。値は data/raw/elderly_research.json の items.public_pension_deduction から写した",
     "under_65": [
      [
       600000,
       0,
       0
      ],
      [
       1300000,
       1.0,
       600000
      ],
      [
       4100000,
       0.75,
       275000
      ],
      [
       7700000,
       0.85,
       685000
      ],
      [
       10000000,
       0.95,
       1455000
      ],
      [
       null,
       1.0,
       1955000
      ]
     ],
     "age_65_plus": [
      [
       1100000,
       0,
       0
      ],
      [
       3300000,
       1.0,
       1100000
      ],
      [
       4100000,
       0.75,
       275000
      ],
      [
       7700000,
       0.85,
       685000
      ],
      [
       10000000,
       0.95,
       1455000
      ],
      [
       null,
       1.0,
       1955000
      ]
     ],
     "table_format": "[公的年金等の収入金額の上限, 率, 引く額]。雑所得 = 収入金額 × 率 − 引く額。収入金額が上限以下である最初の行を使う(最初の行は雑所得が0円)。公的年金等控除額 = 収入金額 − 雑所得。行の境目の収入金額では、上の行と下の行の額が同じになる",
     "age_65": 65,
     "age_rule": "年齢はその年の12月31日時点で判定する(国税庁の表の区分は「65歳未満」「65歳以上」)。計算では、その年に達する満年齢で判定する",
     "condition": "公的年金等に係る雑所得以外の合計所得金額が1,000万円以下の表。これを超える場合の表(控除額が10万円または20万円少ない)は、計算に入れていない",
     "resident_tax": "住民税の計算にも同じ表を使う。総務省資料: 公的年金等控除は所得計算上の控除で、地方税法に特別の定めがなく所得税の例による(地方税法313条2項)。住民税は前年の収入に対して課税する",
     "past_years": "過去の年の表は調べていない。過去の年にも、この表を当てる",
     "effective": "令和2年分以後の所得税(2026年分も同じ表)。国税庁ページは令和8年4月1日現在法令等",
     "status": "調査担当が2026-12-31に出典で確認した値(data/raw/elderly_research.json の status が confirmed)。国税庁の図1を読み取った値",
     "source": [
      {
       "title": "国税庁 タックスアンサー No.1600 公的年金等の課税関係(令和8年4月1日現在法令等)",
       "url": "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1600.htm"
      },
      {
       "title": "国税庁 No.1600 図1 公的年金等に係る雑所得の速算表(令和2年分以後、合計所得金額1,000万円以下)",
       "url": "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/img/1600_01.png"
      },
      {
       "title": "国税庁 No.1600 図2(1,000万円超2,000万円以下)",
       "url": "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/img/1600_02.png"
      },
      {
       "title": "総務省 自治税務局市町村税課 資料4「公的年金等控除における合計所得金額について」(2021年9月28日)",
       "url": "https://www.soumu.go.jp/main_content/000775063.pdf"
      },
      {
       "title": "日本年金機構 令和8年度税制改正による公的年金等に係る主な改正事項",
       "url": "https://www.nenkin.go.jp/oshirase/taisetu/kojin/2026/202606/0617.html"
      },
      {
       "title": "財務省 令和8年度税制改正の大綱の概要",
       "url": "https://www.mof.go.jp/tax_policy/tax_reform/outline/fy2026/08taikou_gaiyou.htm"
      }
     ]
    },
    "care_premium_65_plus": {
     "note": "65歳以上の介護保険料(第1号被保険者の保険料)。値は data/raw/elderly_research.json の items.care_premium_65_plus から写した",
     "base_monthly_yen": 6225,
     "base_basis": "第9期計画期間(2024〜2026年度)の基準額の、全国の保険者の加重平均。基準額は第5段階(割合1.0)の額。実際の額は市町村ごとに違い、段階の数や割合を国の標準から変えている市町村もある",
     "months_per_year": 12,
     "formula": "年額 = base_monthly_yen × months_per_year × その段階の rate",
     "min_age": 65,
     "since_year": 2000,
     "since_year_note": "「その年の制度で計算する」を選んだ場合に、この年より前の年には、65歳以上の介護保険料と介護の給付を計上しない。介護保険の制度が始まった年(2000年4月)。2026-12-31に出典で確認(厚生労働省老健局「介護保険制度の概要」: 平成12年4月 介護保険法施行)。65歳以上の保険料に、制度の開始時の特別対策(徴収の猶予や軽減)があったかどうかは確認していない。年の途中の開始を月数で按分せず、2000年は1年分を計上する",
     "stages": [
      {
       "stage": 1,
       "taxed": false,
       "pension_income_etc_max_yen": 826500,
       "rate": 0.285
      },
      {
       "stage": 2,
       "taxed": false,
       "pension_income_etc_max_yen": 1200000,
       "rate": 0.485
      },
      {
       "stage": 3,
       "taxed": false,
       "pension_income_etc_max_yen": null,
       "rate": 0.685
      },
      {
       "stage": 6,
       "taxed": true,
       "total_income_below_yen": 1200000,
       "rate": 1.2
      },
      {
       "stage": 7,
       "taxed": true,
       "total_income_below_yen": 2100000,
       "rate": 1.3
      },
      {
       "stage": 8,
       "taxed": true,
       "total_income_below_yen": 3200000,
       "rate": 1.5
      },
      {
       "stage": 9,
       "taxed": true,
       "total_income_below_yen": 4200000,
       "rate": 1.7
      },
      {
       "stage": 10,
       "taxed": true,
       "total_income_below_yen": 5200000,
       "rate": 1.9
      },
      {
       "stage": 11,
       "taxed": true,
       "total_income_below_yen": 6200000,
       "rate": 2.1
      },
      {
       "stage": 12,
       "taxed": true,
       "total_income_below_yen": 7200000,
       "rate": 2.3
      },
      {
       "stage": 13,
       "taxed": true,
       "total_income_below_yen": null,
       "rate": 2.4
      }
     ],
     "stages_format": "国が示す標準の13段階のうち、本人1人の世帯で当てはまる段階。taxed は本人の住民税が課税かどうか。課税でない場合は、年金収入等が pension_income_etc_max_yen 以下である最初の行(null は上限なし)。課税の場合は、合計所得金額が total_income_below_yen 未満である最初の行(null は上限なし)。rate は基準額にかける割合で、第1〜3段階は公費による軽減の後の割合",
     "pension_income_etc": "年金収入等 = 公的年金等の収入金額 +(合計所得金額 − 公的年金等に係る雑所得)。第1段階と第2段階の境の 826,500円 は2026年度の額(2024年度 800,000円、2025年度 809,000円)",
     "welfare_stage": 1,
     "welfare_stage_note": "生活保護を受けている年は第1段階とする(標準の段階の第1段階の条件)",
     "unused_stages": [
      {
       "stage": 4,
       "rate": 0.9,
       "condition": "世帯に市町村民税の課税者がいる。本人は市町村民税非課税で、年金収入等が826,500円以下"
      },
      {
       "stage": 5,
       "rate": 1.0,
       "condition": "世帯に市町村民税の課税者がいる。本人は市町村民税非課税で、年金収入等が826,500円超。この段階が基準額"
      }
     ],
     "unused_stages_note": "第4段階と第5段階は、本人が非課税で、同じ世帯に住民税が課税の人がいる場合の段階。世帯の課税の状況の入力がないので、本人1人の世帯とみなし、この2つの段階は使わない",
     "limits": "所得は前年ではなくその年の額で判定する。令和8年度だけの特例(給与所得控除の改正で段階が変わる人を改正前の段階に置く)、譲渡所得の特別控除を引く扱い、市町村ごとの基準額と段階の違い、端数の処理は入れていない",
     "effective": "第9期計画期間(2024〜2026年度)。第1・第4段階の年金収入等の基準は2024年度80万円、2025年度80.9万円、2026年度82.65万円",
     "status": "調査担当が2026-12-31に出典で確認した値(data/raw/elderly_research.json の status が confirmed)。since_year(制度の開始 2000年4月)と、年金収入等の基準 826,500円(介護保険法施行令の現行の条文)も、2026-12-31に出典で確認",
     "source": [
      {
       "title": "厚生労働省 第9期計画期間における介護保険の第1号保険料について(令和6年5月14日)",
       "url": "https://www.mhlw.go.jp/stf/newpage_40211.html"
      },
      {
       "title": "厚生労働省老健局介護保険計画課 事務連絡「第9期計画期間に向けた第1号保険料に関する検討について(見直し内容及び諸係数)」介護保険最新情報 Vol.1190(令和5年12月22日)。標準乗率、公費軽減割合、基準所得金額、政令案の新旧対照",
       "url": "https://www.mhlw.go.jp/content/001182658.pdf"
      },
      {
       "title": "社会保障審議会介護保険部会(第139回)資料1「第1号保険料の在り方について」(令和8年11月26日)。82.65万円を入れた現行の13段階の図",
       "url": "https://www.mhlw.go.jp/content/12300000/001772488.pdf"
      },
      {
       "title": "社会保障審議会介護保険部会(第126回)資料3「介護保険料等における基準額の調整」(令和7年10月9日)。80.9万円→826,500円",
       "url": "https://www.mhlw.go.jp/content/12300000/001576452.pdf"
      },
      {
       "title": "介護保険最新情報 Vol.1347 介護保険法施行令の一部を改正する政令の公布について(令和7年1月22日)。80万円→80.9万円、令和7年4月1日施行",
       "url": "https://www.mhlw.go.jp/content/001381907.pdf"
      },
      {
       "title": "介護保険最新情報 Vol.1449 介護保険法施行令の一部を改正する政令の公布について(令和7年12月19日)。令和8年度の特例",
       "url": "https://www.mhlw.go.jp/content/001617054.pdf"
      },
      {
       "title": "介護保険法施行令(平成10年政令第412号)第38条第1項第1号ハ、第4号イ、第39条(現行条文。令和7年11月27日政令第394号で改正、令和8年4月1日施行)(e-Gov 法令API)",
       "url": "https://laws.e-gov.go.jp/api/1/lawdata/410CO0000000412"
      },
      {
       "title": "厚生労働省老健局「介護保険制度の概要」(1ページ「1997年 介護保険法成立、2000年 介護保険法施行」、22ページ「平成12年4月 介護保険法施行」)",
       "url": "https://www.mhlw.go.jp/content/001512842.pdf"
      },
      {
       "title": "厚生労働省「介護保険制度の概要」のページ",
       "url": "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/hukushi_kaigo/kaigo_koureisha/gaiyo/index.html"
      }
     ]
    },
    "late_elderly_medical": {
     "note": "75歳以上の後期高齢者医療の保険料。値は data/raw/elderly_research.json の items.late_elderly_medical_premium から写した",
     "basis": "令和8・9年度の全国平均の保険料率(子ども分と賦課限度額は令和8年度)。保険料率は都道府県(広域連合)ごとに違う(均等割 48,800〜69,800円、所得割率 8.50〜11.79%)",
     "min_age": 75,
     "since_year": 2008,
     "since_year_note": "「その年の制度で計算する」を選んだ場合に、この年より前の年の75歳以上には、後期高齢者医療の保険料の代わりに国民健康保険の保険料を計算する。後期高齢者医療の制度が始まった年(2008年4月)。2026-12-31に出典で確認(平成20年版厚生労働白書 資料編: 新たな高齢者医療制度の創設【平成20年4月〜】)。年の途中の開始を月数で按分せず、2008年は1年分を計上する",
     "per_capita_yen": {
      "medical": 56083,
      "child": 1351
     },
     "income_rate": {
      "medical": 0.1017,
      "child": 0.0025
     },
     "cap_yen": {
      "medical": 850000,
      "child": 21000
     },
     "parts_format": "medical は医療分、child は子ども・子育て支援金の分(令和8年度から)。年額 = 均等割額 × (1 − 軽減の割合) + (総所得金額等 − base_deduction) × 所得割率。医療分と子ども分をそれぞれ計算し、それぞれ cap_yen を上限にする",
     "base_deduction": 430000,
     "base_deduction_note": "住民税の基礎控除。合計所得金額が2,400万円を超える場合の逓減は入れていない",
     "per_capita_reduction": {
      "base_yen": 430000,
      "tiers": [
       [
        0,
        0.7
       ],
       [
        310000,
        0.5
       ],
       [
        570000,
        0.2
       ]
      ],
      "tiers_format": "[被保険者1人当たりの加算額, 軽減の割合]。軽減の判定に使う所得 ≤ base_yen + 加算額 × insured_persons である最初の行の割合だけ、均等割額を減らす。どの行にも当たらなければ軽減はない",
      "insured_persons": 1,
      "insured_persons_note": "本人1人の世帯とみなす。実際は、同じ世帯の被保険者と世帯主の所得の合計で判定し、給与や年金の所得がある人が2人以上の世帯では base_yen に10万円 ×(その人数 − 1)を足す",
      "pension_income_deduction_yen": 150000,
      "pension_income_deduction_min_age": 65,
      "pension_income_deduction_note": "65歳以上の人は、軽減の判定のときだけ、公的年金等の雑所得から15万円を引く(所得割の計算には使わない)。高齢者の医療の確保に関する法律施行令 附則第3条(当分の間の措置)による。対象は、前年に65歳以上の公的年金等控除を受けた人で、年金だけの人に限らない(給与と年金の両方がある人も、年金の所得の部分から引く)。2026-12-31に、政令の条文と厚生労働省の資料(令和8年度の対象者の所得要件の表)で確認した。それまでは、資料の年金収入の例からの逆算だった。資料にある単身の年金収入の例(7割 168万円、5割 199万円、2割 225万円。pension_example_single_yen)とも一致する",
      "pension_example_single_yen": [
       1680000,
       1990000,
       2250000
      ],
      "not_included": "医療分の7割軽減に、令和8・9年度に広域連合の判断で足せる0.2割の軽減。被用者保険の被扶養者だった人の軽減"
     },
     "effective": "令和8・9年度(2026・2027年度)の全国平均。子ども分と賦課限度額は令和8年度",
     "status": "調査担当が2026-12-31に出典で確認した値(data/raw/elderly_research.json の status が confirmed)。since_year(制度の開始 2008年4月)と、軽減の判定の15万円(高齢者の医療の確保に関する法律施行令 附則第3条)も、2026-12-31に出典で確認",
     "source": [
      {
       "title": "厚生労働省 報道発表「後期高齢者医療制度の令和8・9年度の保険料率について」(令和8年4月10日)",
       "url": "https://www.mhlw.go.jp/stf/newpage_72371.html"
      },
      {
       "title": "同 別添PDF(都道府県別の保険料率)",
       "url": "https://www.mhlw.go.jp/content/12403500/001689077.pdf"
      },
      {
       "title": "第219回社会保障審議会医療保険部会 資料1「後期高齢者保険料について」(令和8年11月5日)。賦課限度額85万円・2.1万円、軽減の基準",
       "url": "https://www.mhlw.go.jp/content/12401000/001765879.pdf"
      },
      {
       "title": "第207回社会保障審議会医療保険部会 資料3「後期高齢者医療の保険料の賦課限度額について」(令和7年12月12日)",
       "url": "https://www.mhlw.go.jp/content/12401000/001610193.pdf"
      },
      {
       "title": "厚生労働省 後期高齢者医療制度被保険者実態調査 用語の解説(令和7年9月30日時点)。旧ただし書方式、基礎控除43万円、負担区分",
       "url": "https://www.mhlw.go.jp/content/kouki_jittai_yougo_1.pdf"
      },
      {
       "title": "高齢者の医療の確保に関する法律施行令(平成19年政令第318号)第18条第5項、附則第3条(e-Gov 法令API)",
       "url": "https://laws.e-gov.go.jp/api/1/lawdata/419CO0000000318"
      },
      {
       "title": "東京都保健医療局「4 保険料 (2)保険料の軽減策」",
       "url": "https://www.hokeniryo.metro.tokyo.lg.jp/kenkou/kokuho/kouki/keigennsaku"
      },
      {
       "title": "平成20年版厚生労働白書 資料編 ②保健医療(1)医療保険(「2 新たな高齢者医療制度の創設【平成20年4月〜】(1)75歳以上の高齢者を対象とした長寿医療制度(後期高齢者医療制度)の創設」)",
       "url": "https://www.mhlw.go.jp/wp/hakusyo/kousei/08-2/kousei-data/PDF/20010201.pdf"
      }
     ]
    },
    "average_pension": {
     "note": "65歳以上の人の比較の相手(65歳まで平均的な会社員として働き、65歳から平均的な厚生年金を受けている人)に使う年金額。値は data/raw/elderly_research.json の items.average_pension から写した",
     "employees_pension_monthly_yen": 154747,
     "months_per_year": 12,
     "definition": "厚生年金保険(第1号。民間の被用者)の老齢年金(受給資格期間25年以上に相当)の平均。併給する老齢基礎年金の月額を含む。共済(第2〜4号)の分は含まない。受給者(実際に年金を受けている人)の平均で、男女の計",
     "by_sex_beneficiaries_monthly_yen": {
      "male": 174637,
      "female": 114375
     },
     "by_sex_note": "男女別は受給権者(全額支給停止の人を含む)の平均。計算には使っていない",
     "start_age": 65,
     "start_age_note": "比較の相手が働くのをやめる年齢と、年金を受け始める年齢。64歳の年まで働き、65歳の年から年金を受ける",
     "as_of": "令和7年度末(2026年3月末)",
     "status": "調査担当が2026-12-31に出典で確認した値(data/raw/elderly_research.json の status が confirmed)",
     "source": [
      {
       "title": "厚生労働省年金局「令和7年度 厚生年金保険・国民年金事業の概況」(令和8年12月)。表6、表9、表12、表13、表20、表23、参考資料2",
       "url": "https://www.mhlw.go.jp/content/001778802.pdf"
      }
     ]
    },
    "spouse_deduction": {
     "note": "配偶者控除の額。配偶者を扶養していた期間を入力した年に、所得税と住民税の計算で所得から引く(docs/method.md の 3.10)。表は [本人の合計所得金額の上限, 控除額] の並び。上限は「以下」で、null は上限なし。本人が elderly_age 歳以上の年は、配偶者も同じ年齢とみなし、elderly(老人控除対象配偶者)の表を使う",
     "income_tax": [
      [
       9000000,
       380000
      ],
      [
       9500000,
       260000
      ],
      [
       10000000,
       130000
      ],
      [
       null,
       0
      ]
     ],
     "resident_tax": [
      [
       9000000,
       330000
      ],
      [
       9500000,
       220000
      ],
      [
       10000000,
       110000
      ],
      [
       null,
       0
      ]
     ],
     "elderly_age": 70,
     "elderly": {
      "income_tax": [
       [
        9000000,
        480000
       ],
       [
        9500000,
        320000
       ],
       [
        10000000,
        160000
       ],
       [
        null,
        0
       ]
      ],
      "resident_tax": [
       [
        9000000,
        380000
       ],
       [
        9500000,
        260000
       ],
       [
        10000000,
        130000
       ],
       [
        null,
        0
       ]
      ]
     },
     "since": "本人の合計所得金額による段階は、所得税は2018年分から、住民税は2019年度分から。それより前は、本人の所得によらず一律(所得税38万円、70歳以上48万円。住民税33万円、70歳以上38万円)。計算では、現在の表を全期間に当てる",
     "status": "2027-01-01に出典で確認",
     "source": [
      {
       "title": "国税庁「確定申告の手引き 配偶者(特別)控除」",
       "url": "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2026/03/order3/3-3_17.htm"
      },
      {
       "title": "国税庁 タックスアンサー No.1191 配偶者控除",
       "url": "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1191.htm"
      },
      {
       "title": "広島市「平成31年度からの個人市民税・県民税の主な税制改正」",
       "url": "https://www.city.hiroshima.lg.jp/living/zei/1006016/1025582/1019127.html"
      },
      {
       "title": "和歌山県「個人県民税 所得控除(配偶者控除・配偶者特別控除)」",
       "url": "https://www.pref.wakayama.lg.jp/prefg/010500/kenzei/kojinkenmin/haigusyakoujo.html"
      }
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
    "work_income_year": 2025,
    "funding": {
     "year": 2025,
     "total_yen": 253478200000000,
     "population": 122972528,
     "items": [
      {
       "key": "individual",
       "label": "個人が払う税と保険料",
       "yen": 170228800000000
      },
      {
       "key": "corporate",
       "label": "会社が払う税",
       "yen": 39362800000000
      },
      {
       "key": "other_tax",
       "label": "資産にかかる税、その他の税",
       "yen": 17637000000000
      },
      {
       "key": "other_revenue",
       "label": "税と保険料以外の収入",
       "yen": 23650000000000
      },
      {
       "key": "borrowing",
       "label": "借入",
       "yen": 2599600000000
      }
     ],
     "by_year": {
      "first": 1994,
      "last": 2025,
      "keys": [
       "individual",
       "corporate",
       "other_tax",
       "other_revenue",
       "borrowing"
      ],
      "oku_yen": [
       [
        956516,
        214277,
        152982,
        200452,
        206782
       ],
       [
        994280,
        224360,
        155924,
        208243,
        244595
       ],
       [
        1009155,
        248578,
        151977,
        209741,
        240117
       ],
       [
        1059006,
        229116,
        149516,
        212441,
        197717
       ],
       [
        1039056,
        205497,
        143930,
        207709,
        566795
       ],
       [
        1028882,
        185528,
        145680,
        206970,
        392949
       ],
       [
        1061343,
        201749,
        150513,
        193736,
        346120
       ],
       [
        1058519,
        189785,
        149620,
        189708,
        330758
       ],
       [
        1022982,
        163500,
        138745,
        172081,
        405904
       ],
       [
        1010579,
        167971,
        132749,
        194320,
        369889
       ],
       [
        1025492,
        191533,
        133717,
        207920,
        269314
       ],
       [
        1054059,
        228288,
        135049,
        205699,
        215640
       ],
       [
        1085824,
        258926,
        131395,
        183806,
        163710
       ],
       [
        1116438,
        260686,
        133651,
        176767,
        156950
       ],
       [
        1102841,
        200248,
        133789,
        172996,
        278715
       ],
       [
        1053518,
        128835,
        130314,
        153921,
        504050
       ],
       [
        1069399,
        159187,
        131763,
        147477,
        450656
       ],
       [
        1093562,
        169628,
        134846,
        145047,
        447936
       ],
       [
        1120620,
        185579,
        130833,
        144409,
        411934
       ],
       [
        1160242,
        209644,
        133872,
        153339,
        376468
       ],
       [
        1235446,
        233595,
        139339,
        167414,
        271532
       ],
       [
        1297965,
        232991,
        139623,
        207238,
        194933
       ],
       [
        1318525,
        225002,
        141570,
        200678,
        189583
       ],
       [
        1349986,
        249094,
        145631,
        182917,
        164530
       ],
       [
        1381207,
        262081,
        147477,
        178536,
        134956
       ],
       [
        1392187,
        255067,
        148093,
        172481,
        175128
       ],
       [
        1414834,
        249051,
        147752,
        161801,
        556147
       ],
       [
        1475273,
        293359,
        152639,
        163966,
        358521
       ],
       [
        1518819,
        328848,
        159781,
        184393,
        199588
       ],
       [
        1550129,
        327150,
        167368,
        203239,
        119007
       ],
       [
        1615750,
        350330,
        169829,
        219787,
        90634
       ],
       [
        1702288,
        393628,
        176370,
        236500,
        25996
       ]
      ]
     }
    }
   },
   "cpi": {
    "first": 1970,
    "last": 2025,
    "name": "消費者物価指数（総合）2025年基準",
    "values": [
     27.6,
     29.4,
     30.9,
     34.5,
     42.5,
     47.4,
     51.9,
     56.1,
     58.5,
     60.7,
     65.4,
     68.5,
     70.5,
     71.7,
     73.4,
     74.9,
     75.3,
     75.4,
     75.9,
     77.7,
     80.1,
     82.7,
     84.1,
     85.2,
     85.7,
     85.7,
     85.7,
     87.3,
     87.8,
     87.5,
     86.9,
     86.3,
     85.6,
     85.3,
     85.3,
     85.0,
     85.3,
     85.3,
     86.5,
     85.3,
     84.7,
     84.5,
     84.4,
     84.7,
     87.1,
     87.7,
     87.6,
     88.1,
     88.9,
     89.3,
     89.3,
     89.1,
     91.4,
     94.3,
     96.9,
     100.0
    ]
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
   },
   "care": {
    "year": 2025,
    "min_age": 40,
    "groups": [
     {
      "label": "40～64歳",
      "from": 40,
      "to": 64,
      "benefit": 4105
     },
     {
      "label": "65～69歳",
      "from": 65,
      "to": 69,
      "benefit": 34620
     },
     {
      "label": "70～74歳",
      "from": 70,
      "to": 74,
      "benefit": 68666
     },
     {
      "label": "75～79歳",
      "from": 75,
      "to": 79,
      "benefit": 137166
     },
     {
      "label": "80～84歳",
      "from": 80,
      "to": 84,
      "benefit": 315841
     },
     {
      "label": "85～89歳",
      "from": 85,
      "to": 89,
      "benefit": 675840
     },
     {
      "label": "90～94歳",
      "from": 90,
      "to": 94,
      "benefit": 1271774
     },
     {
      "label": "95歳以上",
      "from": 95,
      "to": null,
      "benefit": 2088957
     }
    ]
   }
  };
})(typeof window !== 'undefined' ? window : globalThis);
