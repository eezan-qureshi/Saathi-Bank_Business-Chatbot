# Saathi Bank Assistant (Streamlit + Groq)

Ek fictional bank ka chatbot jo memory rakhta hai, knowledge file se jawab deta hai, aur sensitive details (PIN/OTP/CVV/card/CNIC) model ko bhejne se pehle chhupa deta hai.

## Folder structure

```
saathi_bank_chatbot/
├── app.py                         # poori app
├── requirements.txt               # libraries
├── .env                           # aapki GROQ_API_KEY (secret, share na karein)
├── .env.example                   # sample
├── .gitignore
├── README.md
└── data/
    └── saathi_bank_knowledge.txt  # bank ki knowledge file
```

## VS Code mein chalane ke steps

1. **Python install** hona chahiye (3.10 ya upar). Check karein: `python --version`
2. VS Code mein **File > Open Folder** se `saathi_bank_chatbot` folder kholein.
3. **Terminal kholein**: `Ctrl + ~` (ya Terminal > New Terminal).
4. **Virtual environment banayein:**
   ```
   python -m venv venv
   ```
5. **Activate karein:**
   - Windows (PowerShell / CMD): `venv\Scripts\activate`
   - Mac / Linux: `source venv/bin/activate`

   Agar PowerShell mein "running scripts is disabled" error aaye, ek baar yeh chalayein:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` phir dobara activate karein.
6. VS Code ke neeche right mein ya `Ctrl+Shift+P` > **Python: Select Interpreter** se `venv` wala interpreter chunein.
7. **Libraries install karein:**
   ```
   pip install -r requirements.txt
   ```
8. **API key lagayein:** `.env` file kholein aur `paste_your_groq_api_key_here` ki jagah apni asli Groq key likhein (quotes ke baghair):
   ```
   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxx
   ```
   Key yahan se milti hai: https://console.groq.com/keys
9. **App chalayein:**
   ```
   streamlit run app.py
   ```
   Browser mein khud khul jayegi (`http://localhost:8501`). Band karne ke liye terminal mein `Ctrl + C`.

## Aam errors

| Error | Hal |
|---|---|
| `'streamlit' is not recognized` | venv activate nahi hai, ya `pip install -r requirements.txt` nahi chala |
| `GROQ_API_KEY nahi mili` | `.env` file project folder mein honi chahiye aur key sahi likhi ho, phir app restart karein |
| `Knowledge file nahi mili` | `data/saathi_bank_knowledge.txt` maujood honi chahiye |
| `model not found` | sidebar se dusra model chunein ya https://console.groq.com/docs/models dekhein |
| `rate limit` | thora wait karein, ya sidebar mein `llama-3.1-8b-instant` chunein, ya `MAX_MESSAGES` kam karein |

## Security

- `.env` ko kabhi GitHub par upload na karein (`.gitignore` mein already shamil hai).
- Agar key galti se share ho jaye to Groq console se delete karke nayi bana lein.
