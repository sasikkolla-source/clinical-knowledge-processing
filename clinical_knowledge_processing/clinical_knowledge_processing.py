"""Clinical Knowledge Processing (simple base version).

Reads clinical notes, extracts symptoms, conditions, medications and vitals,
stores them in SQLite, and lets you search them.
For learning and demonstration only - not for real clinical decisions.
"""
import re
import sqlite3

DB_FILE = "clinical_knowledge.db"

# Knowledge base: standard term -> words that mean the same thing
KNOWLEDGE = {
    "symptom": {
        "fever": ["fever", "pyrexia"],
        "cough": ["cough", "coughing"],
        "headache": ["headache"],
        "chest pain": ["chest pain"],
        "shortness of breath": ["shortness of breath", "breathlessness", "dyspnea"],
        "fatigue": ["fatigue", "tiredness"],
    },
    "condition": {
        "diabetes": ["diabetes", "diabetes mellitus"],
        "hypertension": ["hypertension", "high blood pressure"],
        "asthma": ["asthma"],
        "pneumonia": ["pneumonia"],
    },
    "medication": {
        "paracetamol": ["paracetamol", "acetaminophen"],
        "metformin": ["metformin"],
        "amlodipine": ["amlodipine"],
        "salbutamol": ["salbutamol", "albuterol"],
    },
}

VITALS = {
    "blood pressure": r"\b(?:bp|blood pressure)\s*(?:is|of|:)?\s*(\d{2,3}/\d{2,3})",
    "heart rate": r"\b(?:hr|heart rate|pulse)\s*(?:is|of|:)?\s*(\d{2,3})",
    "temperature": r"\b(?:temp|temperature)\s*(?:is|of|:)?\s*(\d{2,3}(?:\.\d)?)",
}

# A term is negated if one of these appears earlier in the same clause
NEGATION = re.compile(r"\b(no|not|denies|denied|without|negative for)\b")
CLAUSE_BREAK = re.compile(r"[.;\n]|\bbut\b|\bhowever\b")


def extract(note):
    """Return a list of (category, term, value, status) found in a note."""
    text = note.lower()
    results = set()

    for clause in CLAUSE_BREAK.split(text):
        for category, terms in KNOWLEDGE.items():
            for term, synonyms in terms.items():
                for word in synonyms:
                    match = re.search(rf"\b{re.escape(word)}\b", clause)
                    if match:
                        negated = NEGATION.search(clause[:match.start()])
                        status = "absent" if negated else "present"
                        results.add((category, term, "", status))
                        break

    for name, pattern in VITALS.items():
        for match in re.finditer(pattern, text):
            results.add(("vital", name, match.group(1), "recorded"))

    return sorted(results)


def connect(path=DB_FILE):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY, patient TEXT, note TEXT);
        CREATE TABLE IF NOT EXISTS findings (
            note_id INTEGER, category TEXT, term TEXT, value TEXT, status TEXT);
    """)
    return db


def add_note(db, patient, note):
    findings = extract(note)
    with db:
        note_id = db.execute(
            "INSERT INTO notes (patient, note) VALUES (?, ?)", (patient, note)
        ).lastrowid
        db.executemany(
            "INSERT INTO findings VALUES (?, ?, ?, ?, ?)",
            [(note_id, *f) for f in findings],
        )
    return findings


def search(db, term):
    term = term.lower().strip()
    # Map a synonym (e.g. "acetaminophen") to its standard term
    for terms in KNOWLEDGE.values():
        for standard, synonyms in terms.items():
            if term in synonyms:
                term = standard
    return db.execute(
        """SELECT n.id, n.patient, f.term, f.value, f.status
           FROM findings f JOIN notes n ON n.id = f.note_id
           WHERE f.term = ? ORDER BY n.id""",
        (term,),
    ).fetchall()


def show(findings):
    if not findings:
        print("  No known terms found.")
    for category, term, value, status in findings:
        print(f"  {category:<11}{term:<22}{value:<9}{status}")


def main():
    db = connect()
    while True:
        print("\n1) Add note  2) Search  3) Demo  4) Exit")
        choice = input("Choose: ").strip()
        if choice == "1":
            patient = input("Patient ID: ").strip()
            show(add_note(db, patient, input("Clinical note: ")))
        elif choice == "2":
            rows = search(db, input("Term: "))
            for note_id, patient, term, value, status in rows:
                print(f"  note {note_id} | {patient} | {term} {value} | {status}")
            if not rows:
                print("  No matches.")
        elif choice == "3":
            note = ("Patient has fever and cough but denies chest pain. "
                    "History of high blood pressure; taking amlodipine. "
                    "BP 150/90, pulse 92, temp 101.2")
            print(note)
            show(add_note(db, "DEMO-001", note))
        elif choice == "4":
            break
        else:
            print("Enter 1, 2, 3 or 4.")
    db.close()


if __name__ == "__main__":
    main()
