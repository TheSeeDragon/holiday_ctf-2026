"""Shared data for the Cuckoo's Egg generators."""
import json
import os

GEN_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(GEN_DIR)
CHALLENGES_DIR = os.path.join(ROOT, "challenges")


def load_config():
    with open(os.path.join(GEN_DIR, "config.json")) as f:
        return json.load(f)


def flag(cfg, body):
    return f"{cfg['flag_prefix']}{{{body}}}"


# Billable accounts: login (8 chars max, as in 4.3BSD), account number,
# client or department, billing address. Scrooge & Marley sells time on its
# machine to City firms, so most accounts belong to clients.
BILLABLE = [
    ("scrooge", "0001", "PARTNERS", "CORNHILL EC3"),
    ("jmarley", "0002", "PARTNERS (DECEASED)", "CORNHILL EC3"),
    ("cratchit", "0110", "COUNTING HOUSE", "CORNHILL EC3"),
    ("fred", "0420", "FRED & TOPPER, BROKERS", "LOMBARD ST EC3"),
    ("topper", "0421", "FRED & TOPPER, BROKERS", "LOMBARD ST EC3"),
    ("fezziwig", "0310", "FEZZIWIG WAREHOUSE", "CHEAPSIDE EC2"),
    ("dwilkins", "0311", "FEZZIWIG WAREHOUSE", "CHEAPSIDE EC2"),
    ("belle", "0510", "CITY BENEVOLENT SOC", "FLEET ST EC4"),
    ("fan", "0511", "CITY BENEVOLENT SOC", "FLEET ST EC4"),
    ("caroline", "0610", "THAMES SHIPPING", "WAPPING E1"),
    ("ashford", "0611", "THAMES SHIPPING", "WAPPING E1"),
    ("blyth", "0612", "THAMES SHIPPING", "WAPPING E1"),
    ("coggins", "0710", "LONDON MUTUAL ASSUR", "THREADNEEDLE EC2"),
    ("dawlish", "0711", "LONDON MUTUAL ASSUR", "THREADNEEDLE EC2"),
    ("everett", "0712", "LONDON MUTUAL ASSUR", "THREADNEEDLE EC2"),
    ("finch", "0810", "CAMDEN GAS LIGHT CO", "CAMDEN TOWN NW1"),
    ("granger", "0811", "CAMDEN GAS LIGHT CO", "CAMDEN TOWN NW1"),
    ("hollis", "0812", "CAMDEN GAS LIGHT CO", "CAMDEN TOWN NW1"),
    ("ingram", "0910", "CORNHILL EXCHANGE", "CORNHILL EC3"),
    ("jessop", "0911", "CORNHILL EXCHANGE", "CORNHILL EC3"),
    ("kemble", "0912", "CORNHILL EXCHANGE", "CORNHILL EC3"),
    ("lowther", "1010", "BOW ST POULTERERS", "BOW ST WC2"),
    ("marsh", "1011", "BOW ST POULTERERS", "BOW ST WC2"),
    ("nettles", "1110", "STRAND PRINTING WORKS", "STRAND WC2"),
    ("osgood", "1111", "STRAND PRINTING WORKS", "STRAND WC2"),
    ("pryor", "1112", "STRAND PRINTING WORKS", "STRAND WC2"),
    ("quill", "1210", "HOLBORN LAW STATIONERS", "HOLBORN WC1"),
    ("rudge", "1211", "HOLBORN LAW STATIONERS", "HOLBORN WC1"),
    ("selby", "1310", "CHEAPSIDE DRAPERS", "CHEAPSIDE EC2"),
    ("tulliver", "1311", "CHEAPSIDE DRAPERS", "CHEAPSIDE EC2"),
]

SYSTEM_ACCOUNTS = ["root", "daemon", "uucp", "news", "operator"]

LOCAL_TTYS = ["tty00", "tty01", "tty02", "tty03", "tty04", "tty05",
              "tty06", "tty08", "tty09", "tty10", "tty11",
              "ttyp0", "ttyp1", "ttyp2", "ttyp3"]
