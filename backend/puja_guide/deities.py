"""Deities in Learn, and how they link to the rest of the app.

Each deity has its own collection of library entries (the `work` name below matches the
ScripturePassage.work of those entries, built from the content sheet). This module adds what
the sheet doesn't hold: the Telugu name, a one-line description, stories about the deity that
live in other collections (the epics, Puranas and festival stories), and the pujas for them.
FESTIVAL_LINKS ties each festival to its deities and its stories, for the calendar.

tests/test_deities.py checks that every id here exists in data/content.json.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Deity:
    work: str  # collection name, e.g. "Ganesha"
    telugu: str
    also: str  # other names
    blurb: str
    related: tuple[str, ...] = ()  # passage ids in other collections
    pujas: tuple[str, ...] = ()


DEITIES: tuple[Deity, ...] = (
    Deity("Ganesha", "వినాయకుడు", "Vinayaka, Ganapati, Vighneshwara",
          "Remover of obstacles, remembered first in every puja.",
          ("pur-11", "fest-5", "fest-6", "pur-12"), ("vinayaka-chavithi", "daily-puja")),
    Deity("Shiva", "శివుడు", "Mahadeva, Shankara, Rudra, Eshwara",
          "The great yogi and family man, worshipped as the linga.",
          ("fest-11", "pur-8-2", "pur-11", "pur-12", "pur-13", "mbh-3-1", "veda-18", "tel-8", "tel-9"),
          ("shivaratri-puja", "karthika-deepam")),
    Deity("Parvati", "పార్వతి", "Gauri, Uma, Annapurna, Lalita",
          "The Mother as Gauri, Annapurna and Lalita.",
          ("fest-7", "fest-8", "pur-11", "pur-12"),
          ("mangala-gowri-vratam", "atla-taddi", "bathukamma-home")),
    Deity("Subrahmanya", "సుబ్రహ్మణ్య స్వామి", "Kumaraswamy, Kartikeya, Skanda, Murugan",
          "The gods' young commander, linked with the serpents.",
          ("pur-12",), ("nagula-chavithi",)),
    Deity("Vishnu", "విష్ణువు", "Narayana, Hari, Srimannarayana",
          "The preserver, who comes down as the avatars.",
          ("pur-1", "pur-0", "pur-2", "pur-4-1", "pur-8-1", "pur-8-2", "pur-8-3", "gita-4-7", "gita-4-8",
           "mbh-13-1", "tel-4"),
          ("daily-puja", "karthika-deepam")),
    Deity("Lakshmi", "లక్ష్మీదేవి", "Sri, Mahalakshmi, Varalakshmi, Padmavati",
          "Goddess of prosperity, health and good fortune.",
          ("pur-8-2", "fest-4", "fest-9", "pur-14", "pur-10-4"), ("varalakshmi-vratam", "deepavali")),
    Deity("Venkateswara", "వేంకటేశ్వర స్వామి", "Srinivasa, Balaji, Govinda, Edukondalavadu",
          "The Lord of the Seven Hills at Tirumala.",
          ("pur-14", "tel-1", "tel-7", "tel-10", "tel-9"), ("venkateswara-puja",)),
    Deity("Satyanarayana", "సత్యనారాయణ స్వామి", "Satyadeva, Annavaram Swamy",
          "Vishnu as the Lord of truth, and his vratam.",
          ("fest-12", "life-7", "life-6"), ("satyanarayana-vratam",)),
    Deity("Narasimha", "నరసింహ స్వామి", "Lakshmi Narasimha, Ugra Narasimha",
          "The lion-man who protects his devotees.",
          ("pur-7-1", "pur-1", "tel-8", "tel-9")),
    Deity("Rama", "శ్రీరాముడు", "Sri Rama, Ramachandra, Raghava, Ramayya",
          "The ideal king and husband, hero of the Ramayana.",
          ("ram-0", "ram-1-2", "ram-1-4", "ram-2-1", "ram-2-2", "ram-3-3", "ram-6-1", "ram-6-3", "ram-6-4",
           "tel-2", "tel-3"),
          ("sri-rama-navami",)),
    Deity("Sita", "సీతాదేవి", "Janaki, Vaidehi, Maithili, Sitamma",
          "Daughter of the earth, strength and dignity.",
          ("ram-1-4", "ram-2-1", "ram-3-1", "ram-5-1", "ram-6-3", "ram-6-4", "ram-7-1"), ("sri-rama-navami",)),
    Deity("Hanuman", "ఆంజనేయ స్వామి", "Anjaneya, Maruti, Pavanaputra",
          "Rama's devotee: strength with humility.",
          ("ram-4-1", "ram-5", "ram-5-1", "ram-6-2", "ram-6-4", "gita-1-20"), ("hanuman-puja",)),
    Deity("Krishna", "శ్రీకృష్ణుడు", "Govinda, Gopala, Kanna, Parthasarathi",
          "The butter thief, flute player and teacher of the Gita.",
          ("pur-10-1", "pur-10-2", "pur-10-3", "pur-10-4", "pur-10-5", "fest-6", "fest-9", "mbh-2-1",
           "mbh-5-1", "mbh-5-2", "mbh-6-1", "mbh-16", "gita-0", "gita-2-47", "gita-4-7", "gita-18-66", "tel-4"),
          ("krishnashtami",)),
    Deity("Ayyappa", "అయ్యప్ప స్వామి", "Manikanta, Dharma Sastha, Hariharaputra",
          "Hariharaputra of Sabarimala, and the 41-day deeksha.",
          ("pur-8-2", "veda-17")),
    Deity("Brahma", "బ్రహ్మ", "Prajapati, Chaturmukha, Pitamaha",
          "The creator, and the vast time every sankalpam names.",
          ("fest-1", "basic-7", "pur-0", "veda-0")),
    Deity("Saraswati", "సరస్వతీదేవి", "Sharada, Vani, Bharati, Chaduvula Talli",
          "Goddess of learning, speech and music.",
          ("life-4", "veda-1"), ("dasara",)),
    Deity("Durga", "దుర్గాదేవి", "Kanaka Durga, Mahishasuramardini, Chandi",
          "The Mother as warrior, and the heart of Dasara.",
          ("fest-8", "mbh-4-1", "mbh-3-1", "fest-7"), ("dasara",)),
    Deity("Kali and the village goddesses", "అమ్మవార్లు", "Mahankali, Yellamma, Pochamma, Gangamma, Sammakka",
          "Kali, Mahankali and the guardian mothers of Telugu villages.",
          ("fest-3", "fest-8", "fest-7"), ("bonalu-home",)),
    Deity("Surya", "సూర్యుడు", "Suryanarayana, Aditya, Bhaskara, Ravi",
          "The sun we see every day, Ratha Saptami and Sankranti.",
          ("mbh-13-1", "mbh-5-3", "ram-6-3"), ("ratha-saptami", "sankranti")),
    Deity("Navagrahas", "నవగ్రహాలు", "The nine grahas, Shani, Rahu, Ketu",
          "The nine grahas, Shani, Rahu kalam and eclipses.",
          ("pur-8-2", "basic-7")),
    Deity("Dattatreya", "దత్తాత్రేయుడు", "Datta, Guru Datta, Sripada Srivallabha",
          "Brahma, Vishnu and Shiva in one, the guru of gurus.",
          ("pur-2",)),
    Deity("Ganga and the sacred rivers", "గంగా, పుణ్యనదులు", "Ganga, Godavari, Krishnaveni",
          "Ganga, the Godavari, the Krishna and the Pushkaralu.",
          ("mbh-1-1", "mbh-6-2", "fest-9")),
    Deity("The Vedic gods", "వేద దేవతలు", "Agni, Indra, Varuna, Vayu, Yama, Kubera",
          "Agni, Indra, Varuna, Yama and the guardians of the directions.",
          ("veda-0", "veda-1", "veda-18", "veda-20", "veda-9", "mbh-3-3", "pur-13", "pur-10-3", "ram-6-1")),
)

BY_WORK: dict[str, Deity] = {d.work: d for d in DEITIES}

# festival id -> (deity collections, story passage ids)
FESTIVAL_LINKS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "sankranti": (("Surya", "Ayyappa"), ("surya-5", "ayyappa-7", "mbh-13-1")),
    "maha-shivaratri": (("Shiva",), ("fest-11", "shiva-4", "shiva-5")),
    "ugadi": (("Brahma",), ("fest-1", "brahma-4")),
    "sri-rama-navami": (("Rama", "Sita"), ("rama-5", "ram-1-2", "ram-1-4", "rama-6")),
    "bonalu": (("Kali and the village goddesses",), ("fest-3", "ammavaru-2")),
    "varalakshmi-vratam": (("Lakshmi",), ("fest-4", "lakshmi-5")),
    "krishnashtami": (("Krishna",), ("pur-10-1", "krishna-9", "krishna-2")),
    "vinayaka-chavithi": (("Ganesha",), ("fest-5", "fest-6", "pur-11", "ganesha-9")),
    "bathukamma": (("Parvati",), ("fest-7", "parvati-7")),
    "dasara": (("Durga", "Saraswati"), ("fest-8", "durga-5", "durga-4", "mbh-4-1")),
    "deepavali": (("Lakshmi", "Krishna"), ("fest-9", "lakshmi-6", "krishna-5")),
    "ratha-saptami": (("Surya",), ("surya-4",)),
    "vasantha-panchami": (("Saraswati",), ("saraswati-4", "saraswati-3")),
    "medaram-jatara": (("Kali and the village goddesses",), ("ammavaru-7",)),
    "akshaya-tritiya": (("Lakshmi", "Narasimha"), ("narasimha-6", "vishnu-6")),
    "narasimha-jayanti": (("Narasimha",), ("pur-7-1", "narasimha-2", "narasimha-8")),
    "hanuman-jayanti": (("Hanuman",), ("hanuman-7", "ram-5-1", "hanuman-3")),
    "tholi-ekadashi": (("Vishnu",), ("vishnu-10",)),
    "guru-purnima": (("Dattatreya",), ("mbh-0", "veda-0", "datta-3")),
    "mangala-gowri": (("Parvati",), ("parvati-7",)),
    "shravana-purnima": ((), ()),
    "atla-taddi": (("Parvati",), ("parvati-7",)),
    "nagula-chavithi": (("Subrahmanya",), ("subrahmanya-6",)),
    "karthika-purnima": (("Shiva",), ("shiva-8", "vishnu-12")),
    "subrahmanya-shashti": (("Subrahmanya",), ("pur-12", "subrahmanya-2", "subrahmanya-6")),
    "mukkoti-ekadashi": (("Venkateswara", "Vishnu"), ("vishnu-10", "venkateswara-6", "vishnu-11")),
}


def festivals_for(work: str) -> list[str]:
    """Festival ids linked to a deity collection, in FESTIVAL_LINKS order."""
    return [fid for fid, (deities, _) in FESTIVAL_LINKS.items() if work in deities]
