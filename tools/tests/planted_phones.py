"""Phone-shaped test inputs, joined from parts when the tests import them.

The repo is public. A phone number written out in it, even a made-up one, can be harvested by a scraper and may
belong to someone (any well-formed Taiwan mobile number can), and it would hit a search of the repo for phone
numbers before launch. So no test writes one out: each is joined here from parts that no phone pattern matches.
"""

# One Taiwan mobile subscriber, written locally.
LOCAL_MOBILE = "09" + "12345678"
LOCAL_MOBILE_DASHED = "09" + "12-345-678"
LOCAL_MOBILE_SPACED = "09" + "12 345 678"

# The same subscriber, written internationally.
INTERNATIONAL_MOBILE = "+886 " + "912 345 678"
INTERNATIONAL_MOBILE_DASHED = "+886-" + "912-345-678"
INTERNATIONAL_MOBILE_PARENTHESIZED = "(+886) " + "912345678"
# With the trunk zero kept after the country code, as many Taiwanese CVs write it.
INTERNATIONAL_MOBILE_WITH_ZERO = "+886 " + LOCAL_MOBILE
INTERNATIONAL_MOBILE_WITH_ZERO_DASHED = "+886 " + LOCAL_MOBILE_DASHED
TEL_URI = "tel:" + "+886" + "912345678"

# A second subscriber, for tests that need a number other than the first.
OTHER_LOCAL_MOBILE = "09" + "87654321"
OTHER_INTERNATIONAL_MOBILE = "+886 " + "987 654 321"

# A US number in the 555-0100 to 555-0199 block, which is reserved for fiction.
US_FICTIONAL = "+1 415 " + "555 0123"

# The first subscriber in groupings that only the digit-run check finds (sitetools.assets.TAIWAN_MOBILE_DIGITS).
LOCAL_MOBILE_DOTTED = "09" + "12.345.678"
LOCAL_MOBILE_PARENTHESIZED = "(09" + "12) 345-678"
LOCAL_MOBILE_SLASHED = "09" + "12/345/678"
INTERNATIONAL_MOBILE_DOTTED = "+886." + "912.345.678"
INTERNATIONAL_MOBILE_WITH_ZERO_PARENTHESIZED = "+886 (0)" + "912 345 678"
INTERNATIONAL_MOBILE_DIGITS_ONLY = "886" + "912345678"

# The first subscriber as a zh-TW input method types it in its fullwidth mode, and with the en dash that an editor's
# autocorrect puts between the groups; sitetools.privacy.fold_text reads both as ASCII.
LOCAL_MOBILE_FULLWIDTH = "".join(chr(0xFF10 + int(digit)) for digit in LOCAL_MOBILE)
LOCAL_MOBILE_EN_DASHED = "09" + "12-345-678".replace("-", "\u2013")
