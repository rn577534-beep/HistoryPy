# বাংলাদেশ ১৯৭১: উৎস-নির্ভর বাংলা স্টার্টার ডেটাসেট

ফাইল: `data/bangladesh-1971-starter.json`

## পরিধি

এটি বাংলাদেশের মুক্তিযুদ্ধের পূর্ণাঙ্গ ইতিহাস নয়। প্রথম পাইলটে তিনটি নির্দিষ্ট নথি/রেকর্ড-সমর্থিত বিষয় রাখা হয়েছে:

- ৭ মার্চ ১৯৭১-এর ভাষণ
- ৬ এপ্রিল ১৯৭১-এ Dacca থেকে পাঠানো মার্কিন কনস্যুলেটের dissent telegram (FRUS Document 19)
- ১৬ ডিসেম্বর ১৯৭১-এর Instrument of Surrender

## উৎসনীতি

1. প্রতিটি event-এর source ID এবং প্রতিটি claim-এর EvidenceLink থাকতে হবে।
2. দাবি যতটুকু উৎসে আছে ততটুকুই লেখা হয়েছে; উৎসের বাইরে ব্যাখ্যা বা কারণ যোগ করা হয়নি।
3. কোনো তারিখ, স্থানাঙ্ক বা অনিশ্চিত তথ্য অনুমান করে পূরণ করা হয়নি।
4. একই মূল দলিলের একাধিক প্রতিলিপিকে স্বাধীন উৎস হিসেবে গণনা করা হয় না। আত্মসমর্পণ দলিলের দুই অনলাইন প্রতিলিপি একই evidence group-এ রাখা হয়েছে।
5. UNESCO রেজিস্টার রেকর্ড, FRUS-এর প্রকাশিত কূটনৈতিক নথি এবং বিশ্ববিদ্যালয় জাদুঘরের দলিল-প্রতিলিপির উৎসের ধরন আলাদা করে চিহ্নিত।
6. লাইসেন্স/কপিরাইটযুক্ত বই বা আর্কাইভের পূর্ণ লেখা কপি করা হয়নি; শুধু সংক্ষিপ্ত নিজস্ব সারাংশ, মেটাডেটা ও উৎস-লিংক রাখা হয়েছে।

## ব্যবহার

```python
from pathlib import Path
from historypy import dataset_from_json, learning_experience_data

dataset = dataset_from_json(
    Path("data/bangladesh-1971-starter.json").read_text(encoding="utf-8")
)
dataset.require_valid()

lesson = learning_experience_data(dataset, "event-march7-speech-1971")
print(lesson["story"])
print(lesson["evidence"])
```

## সীমাবদ্ধতা ও পরবর্তী সম্পাদনা

- তিনটি event-ই পাইলট নমুনা; এগুলো থেকে সমগ্র ১৯৭১-এর ইতিহাসের প্রতিনিধিত্ব দাবি করা যাবে না।
- UNESCO-র পৃষ্ঠা একটি institutional register entry; ভাষণের মূল audiovisual record-এর বিকল্প নয়।
- FRUS Document 19 একটি সরকারি প্রকাশিত transcription; মূল National Archives record-এর scan এই পাইলটে সংরক্ষিত নয়।
- Instrument of Surrender-এর অনলাইন কপি একই মূল দলিলের প্রতিলিপি; স্বাধীন corroboration হিসেবে গণনা করা যাবে না।
- ঢাকা শহরের স্থানাঙ্ক ইচ্ছাকৃতভাবে বাদ; নির্দিষ্ট ঐতিহাসিক স্থানের coordinates পেতে আলাদা স্থান-উৎস লাগবে।
- পরবর্তী পর্যায়ে National Archives of Bangladesh, Asiatic Society of Bangladesh এবং Muktijuddho e-Archive-এর ক্যাটালগ/নথি যাচাই করে আরও ঘটনা যুক্ত করতে হবে। API বা bulk-download অনুমতি আছে—এমন দাবি করা হচ্ছে না।

## যাচাই

`tests/test_bangladesh_1971_dataset.py` ডেটাসেটের schema, referential integrity, event-to-claim-to-evidence links, সাত-অংশের learning output এবং একই দলিলের প্রতিলিপি-নির্ভরতা পরীক্ষা করে।
