# استوديو الورق البياني والرسوم الرقمية للفيزياء

[English](README.md) · **العربية** · [🤖 دليل الذكاء الاصطناعي](AI_GUIDE.md) · [التوثيق](CITATION.cff)

أداة بايثون خفيفة (`matplotlib` + `numpy` فقط) بُنيت لتقارير مختبرات الفيزياء الفعلية وتعمل بوضعين:
1. **وضع الورق البياني الحقيقي (`graph_on_paper.py`):** يصنع ملف PDF بحجم A4 دقيق (`1 cm = 1 cm`) مع صفحة معايرة (`--calibrate`) لتصحيح انحراف الطابعة (`shift_x_mm`, `shift_y_mm`)، ودعم الشبكة الكاملة للورق الأبيض، وجداول القراءات داخل الرسم.
2. **الوضع الرقمي للتقارير والنشر (`figure_mode.py`):** يصنع صوراً بدقة `300 dpi` (`PNG`) وملفات `PDF` متجهة و`results.json` بعرض عمود A4 (`168 × 70 mm`)، مع **قارئ Excel (`.xlsx`) بدون مكتبات إضافية**، ونمط نقطي (`points`)، و`LaTeX (STIX)`، ومطابقة خطية/أسية، وحساب `FWHM`، وإحصاء الفئات + كاوس، وجسر الذكاء الاصطناعي (`figure_ai_api.py`).

## التشغيل السريع
```powershell
python -m pip install -r requirements.txt
python graph_on_paper.py --calibrate
python graph_on_paper.py "examples/Exp 06/Fig 4 - V = 730 V (photo peak).json" --preview
python graph_on_paper.py examples/digital_demo_conductivity.json
python -m unittest tests/test_studio.py -v
```

## قيود موضّحة بصراحة
- وضع الورق يرسم سلسلة واحدة على محاور خطية فقط (استعمل الوضع الرقمي لتعدد السلاسل واللوحات والمحاور اللوغاريتمية).
- اسم ملف المعايرة الافتراضي عربي (`معايرة.pdf`) ما لم تمرر `--out`.
- الطباعة المباشرة غير مضمّنة هنا (اطبع ملف PDF بمقياس **A4 · Actual Size 100%** من أي نظام).
- نصوص `matplotlib` داخل الرسم يُفضّل أن تكون بالإنكليزية/LaTeX لعدم تضمين `arabic-reshaper` و`python-bidi`.

*طُوّر بمساعدة مساعد ذكاء اصطناعي، وموثّق بملف `CITATION.cff` الجاهز لأرشفة Zenodo وDOI.*
