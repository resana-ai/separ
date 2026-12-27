# سپر · امکانات

[معرفی](index.md) · **امکانات** · [دستیار و عامل‌ها](agents.md) · [رابط‌ها](interfaces.md) · [راه‌اندازی](deployment.md) · [English](../en/features.md)

دو نسخهٔ پیشنهاد را مقایسه کنید. تغییر مهلت اطلاع قبلی و تاریخ اجرا را علامت بزنید. متن اصلی را نگه دارید، پرسشی برای رفع ابهام بنویسید و بخش‌های مجاز برای مشاور را انتخاب کنید.

<p align="center"><img src="../figures/features.svg" alt="آغاز کار و راهنماها" width="496"></p>

| راهنما | پیش از شروع |
| --- | --- |
| [بررسی قرارداد](features.md#topic-review-contract) | وارد شوید و فایل قرارداد یا آفر را آماده کنید: PDF، ‏Word، متن یا عکس، کمتر از ۱۵ مگابایت. |
| [نوشتن پیام مذاکره](features.md#topic-negotiate) | بررسی باید تمام شده باشد و حداقل یک مورد باز داشته باشد. |
| [مقایسهٔ دو تا چهار آفر](features.md#topic-compare-offers) | برای هر آفر یک پرونده بسازید. برای مقایسهٔ حقوق، فایل لازم نیست. |
| [درخواست حقوق بهتر](features.md#topic-ask-for-more) | اول شرایط آفر را در پروندهٔ آن ذخیره کنید تا هدف شما با آن مقایسه شود. |
| [دیدن تغییرات قرارداد](features.md#topic-compare-versions) | فایل تازه را در همان پرونده بارگذاری کنید. هر دو نسخه باید بررسی شده باشند. |
| [نوشتن نامه](features.md#topic-letters) | وارد شوید. متن نامه فارسی است. |
| [یادآوری مهلت‌ها](features.md#topic-reminders) | وارد شوید. یادآور می‌تواند جدا باشد یا به یک پرونده وصل شود. |
| [محاسبهٔ حقوق، سنوات و عیدی](features.md#topic-calculate-pay) | ورود لازم نیست. خالص دریافتی و عیدی به جدول تأییدشدهٔ همان سال نیاز دارد. |
| [سؤال حقوق کار](features.md#topic-ask-question) | وارد شوید و نام یا اطلاعات شخصی را در سؤال ننویسید. |
| [درخواست مشاوره](features.md#topic-book-lawyer) | وارد شوید و یک وکیل تأییدشده انتخاب کنید. |
| [اشتراک پرونده با وکیل](features.md#topic-share-case) | وکیل باید مشاورهٔ شما را تأیید کرده باشد. |
| [کار با پنل وکیل](features.md#topic-lawyer-desk) | پروانهٔ وکالت لازم است. |
| [تأیید جدول، متن و وکیل](features.md#topic-approve-reference) | فقط برای تیم رسانا. هر مورد را باید دو نفر متفاوت تأیید کنند. |
| [دانلود یا حذف اطلاعات](features.md#topic-your-data) | با همان حسابی وارد شوید که اطلاعاتش را می‌خواهید. |

![سپر](../../images/workspace.png)

سپر شرایط اصلی و یادداشت‌های بررسی را کنار هم نگه می‌دارد. ابهام‌های قرارداد را برای پیگیری با مشاور متخصص مشخص کنید.

<a id="topic-review-contract"></a>

## بررسی قرارداد

<p align="center"><img src="../figures/guide-review-contract.svg" alt="بررسی قرارداد" width="496"></p>

وارد شوید و فایل قرارداد یا آفر را آماده کنید: PDF، ‏Word، متن یا عکس، کمتر از ۱۵ مگابایت.

### مراحل انجام

1. در «پرونده‌ها» یک پرونده بسازید، نوع همکاری را انتخاب کنید و فایل را بارگذاری کنید.
2. بررسی خودش شروع می‌شود.

### نمونهٔ عملی

تارا برای قرارداد کار در نانوایی پرونده می‌سازد و PDF امضاشده را بارگذاری می‌کند. یکی از موارد بررسی به ساعت کار اشاره دارد ولی خط آخر بند در تصویر نیفتاده است.

تصویر کامل را بارگذاری کنید. در بررسی تازه، مورد مربوط به ساعات کار را باز کنید و پیش از اتکا به آن، نقل‌قول را با متن سند بسنجید.

### بررسی نتیجه

هر مورد بند، دلیل و مادهٔ قانونی را نشان می‌دهد. اگر صفحه‌ای خوانده نشد، نسخهٔ واضح‌تری بارگذاری کنید. بررسی با قواعد ثابت انجام می‌شود و مشاورهٔ حقوقی نیست.

> **نکتهٔ کاربردی**
>
> اگر متن یک هشدار را پیدا نمی‌کنید، همان صفحه را با تصویر اصلی مقایسه کنید. پیش از اتکا به نتیجه، تصویر خواناتری بفرستید.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/cases`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fcases)
- [`POST /v1/cases/{case_id}/documents`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fdocuments)
- [`GET /v1/cases/{case_id}/review`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Freview)
- [`separ.create_case`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=write+separ.create_case)
- [`separ.get_case`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.get_case)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/review-contract) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-negotiate"></a>

## نوشتن پیام مذاکره

<p align="center"><img src="../figures/guide-negotiate.svg" alt="نوشتن پیام مذاکره" width="496"></p>

بررسی باید تمام شده باشد و حداقل یک مورد باز داشته باشد.

### مراحل انجام

1. در نتیجه، موردهایی را که می‌پذیرید یا حل شده مشخص کنید و «نوشتن پیام» را بزنید.

### نمونهٔ عملی

کارفرما محل کار را روشن کرده ولی زمان‌بندی شیفت‌ها هنوز معلوم نیست. آرمان مورد محل کار را حل‌شده علامت می‌زند و از موارد باقی‌مانده پیام می‌سازد.

در متن به دنبال پرسش دربارهٔ شیفت‌ها بگردید. اگر هنوز دربارهٔ محل کار هم سؤال شده، وضعیت آن مورد را ببینید و پیش‌نویس تازه‌ای بسازید.

### بررسی نتیجه

پیام فقط دربارهٔ موردهای باز است. قبل از استفاده آن را ویرایش کنید. سپر آن را برای کسی نمی‌فرستد.

> **نکتهٔ کاربردی**
>
> اگر موضوعی در پیش‌نویس مذاکره نیامده، وضعیتش را در نتیجهٔ بررسی ببینید. موارد حل‌شده در پیام نمی‌آیند.

### رابط‌ها و ابزارهای این کار

- [`PATCH /v1/reviews/{review_id}/flags/{flag_id}`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=patch+%2Fv1%2Freviews%2F%7Breview_id%7D%2Fflags%2F%7Bflag_id%7D)
- [`POST /v1/reviews/{review_id}/negotiation-drafts`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Freviews%2F%7Breview_id%7D%2Fnegotiation-drafts)
- [`separ.update_review_finding`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=write+separ.update_review_finding)
- [`separ.create_negotiation_draft`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=write+separ.create_negotiation_draft)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/negotiate) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-compare-offers"></a>

## مقایسهٔ دو تا چهار آفر

<p align="center"><img src="../figures/guide-compare-offers.svg" alt="مقایسهٔ دو تا چهار آفر" width="496"></p>

برای هر آفر یک پرونده بسازید. برای مقایسهٔ حقوق، فایل لازم نیست.

### مراحل انجام

1. در هر پرونده «شرایط و حقوق» را باز کنید و چیزی را که در آفر آمده بنویسید.
2. در «مقایسهٔ آفرها» عنوان را جست‌وجو کنید.
3. می‌توانید از چند صفحه آفر انتخاب کنید.

### نمونهٔ عملی

لیلا دو پیشنهاد طراحی را مقایسه می‌کند. «نقشهٔ شمال» چهار روز و «نارون» دو روز در هفته دورکاری دارند. لیلا عدد هرکدام را در پروندهٔ خودش وارد می‌کند و هر دو پیشنهاد را برمی‌گزیند.

ببینید چهار روز دورکاری در کدام ستون است. اگر دریافتی خالص در دسترس نیست، حقوق ناخالص و ساعات نوشته‌شده را مقایسه کنید و جای خالی را صفر نگیرید.

### بررسی نتیجه

جدول حقوق ناخالص و خالص، ساعت کار، شرایط، موردهای بررسی و نزدیک‌ترین تاریخ را نشان می‌دهد. خالص دریافتی به جدول تأییدشدهٔ سال نیاز دارد. حقوق گزارش‌شده با تعداد نفر و تاریخ از شفاف می‌آید.

> **نکتهٔ کاربردی**
>
> اگر پیشنهادی در مقایسه نیست، عنوان پرونده و شرایط ذخیره‌شدهٔ آن را بررسی کنید. می‌توانید پیشنهادها را از صفحه‌های مختلف نتایج انتخاب کنید.

### رابط‌ها و ابزارهای این کار

- [`PUT /v1/cases/{case_id}/terms`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=put+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fterms)
- [`POST /v1/offers/search`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Foffers%2Fsearch)
- [`GET /v1/offers/compare`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Foffers%2Fcompare)
- [`separ.update_offer_terms`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=write+separ.update_offer_terms)
- [`separ.compare_offers`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.compare_offers)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/compare-offers) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-ask-for-more"></a>

## درخواست حقوق بهتر

<p align="center"><img src="../figures/guide-ask-for-more.svg" alt="درخواست حقوق بهتر" width="496"></p>

اول شرایط آفر را در پروندهٔ آن ذخیره کنید تا هدف شما با آن مقایسه شود.

### مراحل انجام

1. در پرونده «مذاکره» را باز کنید.
2. حقوق مورد نظر، کمترین رقمی که قبول می‌کنید و دلیل‌هایتان را بنویسید و پیام را با متن آماده یا هوش مصنوعی بنویسید.

### نمونهٔ عملی

کیان می‌خواهد ماهانه ۶۵ میلیون تومان درخواست کند. حداقل شخصی‌اش را ۶۰ میلیون می‌گذارد و مسئولیت پشتیبانی آخر هفته را در دلایلش می‌نویسد.

متنی را که می‌خواهید بفرستید بخوانید. درخواست ۶۵ میلیون و دلیل کار آخر هفته باید در آن باشد. حداقل ۶۰ میلیون را وارد متن ارسالی نکنید.

### بررسی نتیجه

کمترین رقم هیچ‌وقت در پیام نمی‌آید. متنی از هوش مصنوعی که رقمی جز رقم‌های شما داشته باشد کنار گذاشته می‌شود. پیام را ویرایش کنید و خودتان بفرستید.

> **نکتهٔ کاربردی**
>
> اگر پیشنهاد مبلغ پذیرفته نشد، عددها را با مقادیر واردشده تطبیق دهید. هنگام ویرایش پیام هم حداقل مورد قبولتان را در متن ننویسید.

### رابط‌ها و ابزارهای این کار

- [`PUT /v1/cases/{case_id}/negotiation`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=put+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fnegotiation)
- [`POST /v1/cases/{case_id}/negotiation/message`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fnegotiation%2Fmessage)
- [`separ.save_negotiation_plan`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=write+separ.save_negotiation_plan)
- [`separ.write_negotiation_message`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=write+separ.write_negotiation_message)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/ask-for-more) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-compare-versions"></a>

## دیدن تغییرات قرارداد

<p align="center"><img src="../figures/guide-compare-versions.svg" alt="دیدن تغییرات قرارداد" width="496"></p>

فایل تازه را در همان پرونده بارگذاری کنید. هر دو نسخه باید بررسی شده باشند.

### مراحل انجام

1. در «فایل‌ها» دو نسخه را انتخاب کنید.
2. با باز کردن هر مورد، متن اصلی بند را می‌بینید.
3. اگر دست‌کم دو مورد وجود دارد، می‌توانید اولویت‌بندی را به هوش مصنوعی بسپارید.
4. فقط کد قاعده، سطح خطر و نوع تغییر فرستاده می‌شود.
5. انتخاب موفق یک پرسش از سهمیه کم می‌کند.

### نمونهٔ عملی

در پیشنهاد تازه، دورهٔ آزمایشی و بند اطلاع قبلی تغییر کرده‌اند. نیکا هر دو فایل قبلی و جدید را در همان پرونده انتخاب می‌کند و می‌پرسد اول کدام تغییرها را بخواند.

هر تغییر برجسته را باز کنید و بند دقیقش را در هر دو فایل پیدا کنید. اگر مدتی مبهم است، پیش از تصمیم‌گیری همان سؤال را با وکیل مطرح کنید.

### بررسی نتیجه

هر پیشنهاد، متن و نسخهٔ بند را باز می‌کند. اگر هوش مصنوعی در دسترس نباشد، هر دو نسخه را همچنان می‌بینید. برای بررسی حقوقی، وکیل را انتخاب کنید و قبل از اشتراک، دسترسی را ببینید. قواعد هنوز تأیید حقوقی ندارند.

> **نکتهٔ کاربردی**
>
> اگر قرارداد اصلاح‌شده را برای مقایسه نمی‌بینید، مطمئن شوید هر دو فایل در یک پرونده‌اند و بررسی هر دو تمام شده است.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/cases/{case_id}/changes`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fchanges)
- [`POST /v1/cases/{case_id}/changes/highlights`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fchanges%2Fhighlights)
- [`GET /v1/cases/{case_id}/clauses`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fclauses)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/compare-versions) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-letters"></a>

## نوشتن نامه

<p align="center"><img src="../figures/guide-letters.svg" alt="نوشتن نامه" width="496"></p>

وارد شوید. متن نامه فارسی است.

### مراحل انجام

1. «نامه‌ها» را باز کنید، استعفا، درخواست گواهی یا اعتراض را انتخاب و فرم را پر کنید.
2. برای یافتن نامه‌های قبلی، نام کارفرما، نوع یا متن نامه را جست‌وجو کنید.

### نمونهٔ عملی

مینا پیش‌نویس درخواست گواهی کار را آماده کرده است. حین بررسی ایمیل یادش می‌افتد آخرین روز کاری را در زبانهٔ دیگری اصلاح کرده است.

نامهٔ ذخیره‌شده را دوباره باز کنید و تاریخ اصلاح‌شده را پیش از بازبینی ایمیل ببینید. اگر تلاش قبلی در صف است، قبل از ارسال دوباره وضعیت تحویل را بررسی کنید.

### بررسی نتیجه

پیش‌نویس با مادهٔ قانونی آن ساخته می‌شود. این متن‌ها هنوز تأیید حقوقی ندارند. ویرایش کنید، فایل PDF یا Word بگیرید یا پس از بررسی گیرنده، نشانی پاسخ، موضوع و متن ذخیره‌شده، ایمیل بزنید. اگر متن در جای دیگری تغییر کرده، دوباره نسخهٔ ذخیره‌شده را بخوانید. قرار گرفتن در صف، تحویل به گیرنده را ثابت نمی‌کند.

> **نکتهٔ کاربردی**
>
> اگر نامه هنوز در صف است، پیش از ارسال دوباره وضعیتش را بررسی کنید. اگر در زبانهٔ دیگری ویرایشش کرده‌اید، متن ذخیره‌شده را دوباره بخوانید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/letters/{letter_id}`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fletters%2F%7Bletter_id%7D)
- [`PUT /v1/letters/{letter_id}`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=put+%2Fv1%2Fletters%2F%7Bletter_id%7D)
- [`POST /v1/letters/{letter_id}/send`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fletters%2F%7Bletter_id%7D%2Fsend)
- [`separ.get_letter`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.get_letter)
- [`separ.edit_letter`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=write+separ.edit_letter)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/letters) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-reminders"></a>

## یادآوری مهلت‌ها

<p align="center"><img src="../figures/guide-reminders.svg" alt="یادآوری مهلت‌ها" width="496"></p>

وارد شوید. یادآور می‌تواند جدا باشد یا به یک پرونده وصل شود.

### مراحل انجام

1. «یادآورها» را باز کنید و موضوع، تاریخ و اینکه چند روز قبل خبرتان کنیم را انتخاب کنید.
2. قبل از ذخیره، پروندهٔ باز را با جست‌وجوی عنوان یا ورق‌زدن صفحه‌ها پیدا کنید.
3. موضوع، یادداشت، تاریخ یا منبع یادآور را جست‌وجو کنید.

### نمونهٔ عملی

نارون مهلت پاسخ به پیشنهاد را از سه‌شنبه تا پنجشنبه تمدید می‌کند. سام مهلت باز را با نام نارون پیدا می‌کند، پنجشنبه را انتخاب و تاریخ جدید را تأیید می‌کند.

همان هفته را به وقت تهران انتخاب کنید. موعد فعال باید پنجشنبه باشد و سه‌شنبهٔ قبلی در سابقهٔ آن دیده شود.

### بررسی نتیجه

هفتهٔ سررسید را از شنبه تا جمعه به وقت تهران انتخاب کنید. نامه‌های پرونده را باز کنید یا تاریخ را تغییر دهید. با تأیید تاریخ جدید، فقط یادآوری جدید فعال می‌ماند و تاریخ قبلی در سابقه ثبت می‌شود. در رسانا اعلان می‌گیرید. خبرهای محصولات دیگر رسانا، مثلاً رسیدن درخواست شغلی به مرحلهٔ پیشنهاد، با منبع و زمان در همین صفحه است.

> **نکتهٔ کاربردی**
>
> اگر مهلت جمعه یا شنبه را نمی‌بینید، فیلتر هفته را بردارید و تاریخ را جست‌وجو کنید. هفتهٔ نمایش‌داده‌شده از شنبه به وقت تهران آغاز می‌شود.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/reminders/search`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Freminders%2Fsearch)
- [`POST /v1/reminders/{reminder_id}/reschedule`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Freminders%2F%7Breminder_id%7D%2Freschedule)
- [`GET /v1/reminders/calendar`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Freminders%2Fcalendar)
- [`separ.list_reminders`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.list_reminders)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/reminders) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-calculate-pay"></a>

## محاسبهٔ حقوق، سنوات و عیدی

<p align="center"><img src="../figures/guide-calculate-pay.svg" alt="محاسبهٔ حقوق، سنوات و عیدی" width="496"></p>

ورود لازم نیست. خالص دریافتی و عیدی به جدول تأییدشدهٔ همان سال نیاز دارد.

### مراحل انجام

1. «محاسبهٔ حقوق» را باز کنید، نوع محاسبه را انتخاب و مبلغ را به تومان وارد کنید.

### نمونهٔ عملی

آرمان پیشنهاد ماهانهٔ ۴۸ میلیون تومان دارد. در محاسبهٔ حقوق خالص، ۴۸٬۰۰۰٬۰۰۰ وارد می‌کند و تعداد فرزندان را هم بررسی می‌کند.

پیش از ذخیره، واحد مبلغ و سال جدول محاسبه را بررسی کنید. اگر برای آن سال جدول تأییدشده‌ای وجود ندارد، مبلغ خالص را نامشخص بگذارید.

### بررسی نتیجه

نتیجه همهٔ قدم‌ها و جدول استفاده‌شده را نشان می‌دهد. برای ذخیره وارد شوید. اگر جدول تأییدشده‌ای نباشد، سپر همین را می‌گوید و حدس نمی‌زند.

> **نکتهٔ کاربردی**
>
> اگر نتیجه ده برابر انتظار است، ببینید مبالغ ریالی را در کادر تومان ننوشته‌اید. سال کنار محاسبه را هم بررسی کنید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/rule-sets`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Frule-sets)
- [`POST /v1/calculations/net-pay`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fcalculations%2Fnet-pay)
- [`POST /v1/calculations`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fcalculations)
- [`separ.show_pay_tables`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.show_pay_tables)
- [`separ.calculate_rights`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.calculate_rights)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/calculate-pay) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-ask-question"></a>

## سؤال حقوق کار

<p align="center"><img src="../figures/guide-ask-question.svg" alt="سؤال حقوق کار" width="496"></p>

وارد شوید و نام یا اطلاعات شخصی را در سؤال ننویسید.

### مراحل انجام

1. در «سؤال‌ها» یک سؤال روشن بنویسید و دکمهٔ پرسیدن را بزنید.
2. برای یافتن سؤال‌ها، پاسخ‌ها یا منابع پیشین همهٔ سؤال‌ها را جست‌وجو کنید.

### نمونهٔ عملی

تارا پیش از تغییر شیفت، یک سؤال دربارهٔ اضافه‌کاری در نوع همکاری خودش می‌نویسد. نام و تلفن همکاران را در متن نمی‌آورد.

مادهٔ ارجاع‌شده را باز کنید و عبارت آن را با شرایط تارا بسنجید. اگر سپر متن تأییدشده‌ای پیدا نکرد، سؤال را با مشاور متخصص مطرح کنید.

### بررسی نتیجه

هوش مصنوعی جواب را از متن‌های قانونی تأییدشده می‌نویسد و آن‌ها را نشان می‌دهد. اگر متن مناسبی نباشد، سپر جواب نمی‌دهد. این مشاورهٔ حقوقی نیست.

> **نکتهٔ کاربردی**
>
> اگر منبع تأییدشده‌ای پیدا نشد، سؤال چندبخشی را به چند موضوع جدا تقسیم کنید. نام، اطلاعات تماس و شمارهٔ پرونده را ننویسید.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/questions`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fquestions)
- [`GET /v1/questions`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fquestions)
- [`POST /v1/questions/search`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fquestions%2Fsearch)
- [`separ.ask_labor_law`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.ask_labor_law)
- [`separ.list_questions`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.list_questions)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/ask-question) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-book-lawyer"></a>

## درخواست مشاوره

<p align="center"><img src="../figures/guide-book-lawyer.svg" alt="درخواست مشاوره" width="496"></p>

وارد شوید و یک وکیل تأییدشده انتخاب کنید.

### مراحل انجام

1. در صفحهٔ وکیل روز و ساعت را انتخاب کنید.
2. پرونده را فقط وقتی اضافه کنید که وکیل باید همهٔ آن را ببیند.

### نمونهٔ عملی

لیلا برای گفت‌وگویی اولیه دربارهٔ برنامهٔ کار، وقت سه‌شنبه درخواست می‌کند و پروندهٔ کامل قراردادش را پیوست نمی‌کند.

در «مشاوره‌ها» نام وکیل را پیدا کنید و پاسخ را ببینید. سه‌شنبه را بعد از تأیید قطعی بدانید و دربارهٔ هزینه مستقیماً توافق کنید.

### بررسی نتیجه

وکیل تأیید یا رد می‌کند. در «مشاوره‌ها» همهٔ نوبت‌ها را با نام وکیل یا تاریخ جست‌وجو کنید، صفحهٔ جاری را فیلتر کنید یا نوبت آینده را لغو کنید. دربارهٔ پرداخت با خود وکیل هماهنگ کنید.

> **نکتهٔ کاربردی**
>
> اگر فقط دربارهٔ یک موضوع مشورت می‌خواهید، هنگام رزرو پرونده را پیوست نکنید. پس از تأیید می‌توانید موارد اشتراک‌گذاری را جداگانه انتخاب کنید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/lawyers/{lawyer_id}`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Flawyers%2F%7Blawyer_id%7D)
- [`POST /v1/consultations`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fconsultations)
- [`GET /v1/consultations`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fconsultations)
- [`separ.find_lawyers`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.find_lawyers)
- [`separ.list_consultations`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.list_consultations)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/book-lawyer) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-share-case"></a>

## اشتراک پرونده با وکیل

<p align="center"><img src="../figures/guide-share-case.svg" alt="اشتراک پرونده با وکیل" width="496"></p>

وکیل باید مشاورهٔ شما را تأیید کرده باشد.

### مراحل انجام

1. در پرونده «اشتراک با وکیل» را باز کنید و مشخص کنید چه چیزی، تا چه روزی و با چه اجازه‌ای دیده شود.

### نمونهٔ عملی

سام می‌خواهد وکیل تا جمعه گزارش پروندهٔ انبار را ببیند. بخش‌های قابل مشاهده و تاریخ پایان را مشخص می‌کند و مجوز دریافت فایل را خاموش می‌گذارد.

در پرونده نام وکیل، زمان انقضا و مجوز دریافت فایل را ببینید. اگر بررسی چهارشنبه تمام شد، همان موقع دسترسی را ببندید و سابقهٔ مشاهده را بررسی کنید.

### بررسی نتیجه

هر بار دیدن پرونده ثبت می‌شود. هر وقت بخواهید می‌توانید دسترسی را ببندید.

> **نکتهٔ کاربردی**
>
> اگر وکیل موردی را باز نمی‌کند، وضعیت تأیید مشاوره، زمان پایان دسترسی و فهرست مدارک انتخابی را بررسی کنید.

### رابط‌ها و ابزارهای این کار

- [`POST /v1/cases/{case_id}/shares`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fshares)
- [`GET /v1/cases/{case_id}/shares`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fcases%2F%7Bcase_id%7D%2Fshares)
- [`DELETE /v1/shares/{share_id}`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=delete+%2Fv1%2Fshares%2F%7Bshare_id%7D)
- [`separ.list_case_shares`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.list_case_shares)
- [`separ.stop_sharing_case`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=outward+separ.stop_sharing_case)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/share-case) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-lawyer-desk"></a>

## کار با پنل وکیل

<p align="center"><img src="../figures/guide-lawyer-desk.svg" alt="کار با پنل وکیل" width="496"></p>

پروانهٔ وکالت لازم است.

### مراحل انجام

1. «ثبت‌نام وکیل» را باز کنید و مشخصاتتان را بفرستید.
2. دو نفر از تیم رسانا پروانه را بررسی می‌کنند.

### نمونهٔ عملی

وکیلی درخواست مشاوره و پرونده‌ای مشترک دربارهٔ یک کارفرما دریافت می‌کند. به یاد می‌آورد که قبلاً به همان کارفرما مشاوره داده است.

پرونده را باز نکنید و نبود تعارض منافع را تأیید نکنید. درخواست مشاوره را جداگانه بررسی کنید و در صورت لزوم نپذیرید.

### بررسی نتیجه

درخواست‌ها و پرونده‌های اشتراکی در پنل شما می‌آید. قبل از دیدن هر پرونده باید اعلام کنید که تعارض منافع ندارید.

> **نکتهٔ کاربردی**
>
> اگر در مشاورهٔ تأییدشده پرونده‌ای نمی‌بینید، بررسی کنید آیا موکل آن را به اشتراک گذاشته است. رزرو به‌تنهایی دسترسی به مدارک نمی‌دهد.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/shared-cases`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fshared-cases)
- [`GET /v1/lawyers/me/consultations`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Flawyers%2Fme%2Fconsultations)
- [`POST /v1/consultations/{consultation_id}/decline`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fconsultations%2F%7Bconsultation_id%7D%2Fdecline)
- [`separ.list_consultation_requests`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.list_consultation_requests)
- [`separ.decline_consultation`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=outward+separ.decline_consultation)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/lawyer-desk) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-approve-reference"></a>

## تأیید جدول، متن و وکیل

<p align="center"><img src="../figures/guide-approve-reference.svg" alt="تأیید جدول، متن و وکیل" width="496"></p>

فقط برای تیم رسانا. هر مورد را باید دو نفر متفاوت تأیید کنند.

### مراحل انجام

1. در پنل تیم رسانا هر مورد را با منبع رسمی مقایسه کنید و آن را تأیید کنید، کنار بگذارید یا رد کنید.

### نمونهٔ عملی

بازبین هنگام تطبیق پیش‌نویس یک ماده با متن رسمی متوجه افتادن یک بند می‌شود. ویراستار بند را به پیش‌نویس برمی‌گرداند.

عبارت اصلاح‌شده را دوباره با اصل سند تطبیق دهید. تا ثبت هر دو تأیید لازم برای همین نسخه، مورد را در مرحلهٔ بررسی نگه دارید.

### بررسی نتیجه

تا نفر دوم تأیید نکند، چیزی استفاده یا نمایش داده نمی‌شود. اگر متن را ویرایش کنید، دوباره پیش‌نویس می‌شود.

> **نکتهٔ کاربردی**
>
> اگر متن اصلاح‌شده به پیش‌نویس برگشت، نسخهٔ جدید را با منبع آن مقایسه کنید. تأییدهای متن قبلی به نسخهٔ تازه منتقل نمی‌شود.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/console/provisions`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fconsole%2Fprovisions)
- [`PUT /v1/console/provisions/{provision_id}`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=put+%2Fv1%2Fconsole%2Fprovisions%2F%7Bprovision_id%7D)
- [`POST /v1/console/provisions/{provision_id}/sign-off`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=post+%2Fv1%2Fconsole%2Fprovisions%2F%7Bprovision_id%7D%2Fsign-off)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/approve-reference) · [همهٔ قابلیت‌ها](features.md)

<a id="topic-your-data"></a>

## دانلود یا حذف اطلاعات

<p align="center"><img src="../figures/guide-your-data.svg" alt="دانلود یا حذف اطلاعات" width="496"></p>

با همان حسابی وارد شوید که اطلاعاتش را می‌خواهید.

### مراحل انجام

1. در «حساب» فایل JSON را دانلود کنید یا «حذف اطلاعات من» را بزنید و تأیید کنید.

### نمونهٔ عملی

پس از تسویه، نیکا نسخه‌ای از پرونده‌ها و نامه‌هایش می‌خواهد. خروجی JSON را می‌گیرد و پروندهٔ تسویه را با عنوانی که خودش گذاشته پیدا می‌کند.

مطمئن شوید فایل باز می‌شود و سابقهٔ موردنیاز در آن است. اگر هدف فقط گرفتن نسخه بوده، همین‌جا تمام کنید و گزینهٔ حذف را نزنید.

### بررسی نتیجه

بعد از حذف چیزی برنمی‌گردد. فقط تعداد استفادهٔ این ماه می‌ماند.

> **نکتهٔ کاربردی**
>
> اگر در فایل دانلودشده پرونده‌ای را نمی‌بینید، پیش از درخواست حذف، حسابی را که با آن وارد شده‌اید بررسی کنید.

### رابط‌ها و ابزارهای این کار

- [`GET /v1/me/export`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fme%2Fexport)
- [`GET /v1/cases`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=api&item=get+%2Fv1%2Fcases)
- [`separ.list_my_cases`](../../../apps/web/public/reference/index.html?lang=fa&product=separ&section=tools&item=read+separ.list_my_cases)

[صفحهٔ تعاملی](../../explore.html?lang=fa#guide/your-data) · [همهٔ قابلیت‌ها](features.md)

[معرفی](index.md) · **امکانات** · [دستیار و عامل‌ها](agents.md) · [رابط‌ها](interfaces.md) · [راه‌اندازی](deployment.md)
