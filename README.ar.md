<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner_dark.jpg">
  <img src="docs/images/banner_light.jpg" alt="Kankoon, beside readings with their error bars, the fitted line and the triangle of its slope">
</picture>

# استوديو الورق البياني والرسوم الرقمية للفيزياء

[English](README.md) · **العربية** · [ما الجديد](CHANGELOG.md) · [كل الخيارات](AI_GUIDE.md)

من جدول قراءات المختبر إلى رسم للتقرير، بطريقتين:

- **على ورق بياني بالمقياس الحقيقي.** ملف PDF بحجم A4، كل 1 سم فيه هو 1 سم على الورقة، على ورق بياني حقيقي أو مع طباعة الشبكة. وتُحسب القمة الضوئية أو الخط المستقيم وتُرسم، مع خطوات الحساب للتقرير.
- **شكلاً داخل التقرير.** من لوحة إلى ثلاث، ومحاور لوغاريتمية، ومطابقة بالمربعات الصغرى، وعرض القمة FWHM، وإحصاء العدّ، بصيغتي PNG وPDF.

## من قراءاتك إلى الورقة
عمودان في ملف `.csv` أو Excel `.xlsx`، وعنواناهما في السطر الأول (`L.L (volt), C/R`):
```
python -m pip install -r requirements.txt
python graph_on_paper.py examples/spectrum_730V.csv --analysis photo_peak --peak-from 1.5
```
يختار مقياساً مدوّراً يملأ الورقة، ويرسم، ويطبع خطوات الحساب (`E1` و`E2` و`FWHM` و`R`).

<p align="center"><img src="docs/images/from_csv.png" alt="طيف غاما على الورقة، وعليه القمة الضوئية ونصف ارتفاعها وعرضها" width="420"></p>

| لكي | أضف |
|---|---|
| تقيس قمة ضوئية بعد ضجيج البداية | `--analysis photo_peak --peak-from 1.5` |
| تطرح الخلفية من تحت القمة أولاً | `--background 1.7,2.3` (قيمة x على كل جانب) |
| تجد أفضل خط مستقيم | `--analysis linear_fit` |
| تستعمل عمودين آخرين | `--columns 2,3` |
| ترسم عدة سلاسل على ورقة واحدة | `--columns 1,2,3,4 --ylabel "C/R"` |
| تجعل x على الضلع الطويل | `--landscape` |
| تطبع على ورق بياني حقيقي | `--real-paper` |

بجانب ملف PDF ملف `<الاسم> - graph.json` فيه كل ما رُسم: عدّله وارسمه ثانية.

### عدة سلاسل على ورقة واحدة
<p align="center"><img src="docs/images/three_series.png" alt="ثلاثة أطياف غاما على ورقة واحدة" width="420"></p>

تتحرك القمة الضوئية لكاشف NaI(Tl) إلى اليمين كلما ارتفع الجهد العالي من 730 إلى 750 فولت.

## الطباعة بالمقياس الحقيقي
اطبع الملف بحجم **A4، Actual size (100 %)**. ومرة لكل طابعة اطبع صفحة المعايرة، وصحّح `settings.json` بما تقوله المسطرة:
```
python graph_on_paper.py --calibrate
```

## من المفيد أن تعرف
- محورا الورقة خطيان. للرسم اللوغاريتمي ضع اللوغاريتم في عمود من الجدول، أو ارسم شكلاً للتقرير (`"ylog": true`).
- بلا `--background` تُقاس القمة من الصفر، كما تطلب أوراق مختبر كثيرة.
- العناوين العربية تحتاج matplotlib 3.11، ويثبّتها `pip` مع Python 3.11 أو أحدث.

<sub>طُوّر بمساعدة مساعد ذكاء اصطناعي.</sub>
