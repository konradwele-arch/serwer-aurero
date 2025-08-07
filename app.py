import os
import requests
from flask import Flask, request, jsonify

# Tworzymy naszą aplikację-tłumacza
app = Flask(__name__)

# ==============================================================================
# NASZA "KSIĄŻKA TELEFONICZNA" - Tłumaczy nazwiska i miasta na ID
# Możesz ją w przyszłości rozbudowywać o kolejne osoby i miasta
# ==============================================================================
lekarze_slownik = {
    # klucz (po lewej) piszemy z małej litery i bez polskich znaków dla ułatwienia
    "karbowski": "7686",
    "zielonka": "7563",
    "matysik": "7814",
    "kowalska": "8894",
    "malinouskaya": "8907",
    "wojtanowicz": "9090"
}

miasta_slownik = {
    "warszawa": "1192",
    "zabrze": "1243",
    "poznan": "1200",
    "opole": "1199",
    "gdansk": "1225",
    "lublin": "1239",
    "olsztyn": "1191"
    # "krakow" i inne miasta nie miały widocznego ID na zrzutach, dodaj je w razie potrzeby
}
# ==============================================================================


# To jest adres na naszym moście, pod który będzie pukać ElevenLabs
@app.route('/sprawdz-terminy', methods=['POST'])
def handle_elevenlabs_request():

    # --- ETAP 1: Tłumacz słucha, czego chce ElevenLabs (nazwisk i miast) ---
    print("Otrzymałem zapytanie od ElevenLabs...")
    data_from_elevenlabs = request.json
    search_date = data_from_elevenlabs.get('date')
    doctor_name = data_from_elevenlabs.get('doctorName')
    branch_name = data_from_elevenlabs.get('branchName')
    
    if not all([search_date, doctor_name, branch_name]):
        return jsonify({"error": "Brak danych: date, doctorName, branchName"}), 400

    # --- ETAP 1.5: Tłumacz zagląda do "książki telefonicznej" ---
    print(f"Szukam w słowniku: Lekarz '{doctor_name}', Miasto '{branch_name}'")
    
    # Zamieniamy na małe litery i bez polskich znaków, żeby łatwiej znaleźć
    doctor_name_lower = doctor_name.lower().replace('ł', 'l') # itd. dla innych znaków jeśli trzeba
    branch_name_lower = branch_name.lower()
    
    doctor_id = lekarze_slownik.get(doctor_name_lower)
    branch_id = miasta_slownik.get(branch_name_lower)

    if not doctor_id:
        return jsonify({"error": f"Nie znaleziono lekarza o nazwisku: {doctor_name}"}), 404
    if not branch_id:
        return jsonify({"error": f"Nie znaleziono miasta: {branch_name}"}), 404
        
    print(f"Znalazłem ID! Lekarz: {doctor_id}, Miasto: {branch_id}")

    # --- ETAP 2: Tłumacz zdobywa bilet wstępu (token) do Aurero ---
    print("Próbuję zalogować się do Aurero, aby dostać token...")
    aurero_password = os.environ.get('AURERO_PASSWORD')
    if not aurero_password:
        return jsonify({"error": "Brak skonfigurowanego hasła do Aurero na serwerze."}), 500

    auth_url = 'https://api.aurero.com/v1/auth/token' # UPEWNIJ SIĘ, ŻE POPRAWNY
    
    try:
        auth_response = requests.post(auth_url, json={"password": aurero_password})
        auth_response.raise_for_status()
        fresh_token = auth_response.json()['access_token']
        print("Sukces! Mam świeży token.")
    except Exception as e:
        print(f"Błąd logowania do Aurero: {e}")
        return jsonify({"error": "Błąd autoryzacji w Aurero."}), 500

    # --- ETAP 3: Tłumacz pyta Twoją stronę o wolne terminy ---
    print(f"Pytam Twoją stronę o terminy dla lekarza {doctor_id} na dzień {search_date}...")
    
    ajax_url = 'https://medweed.pl/wp-admin/admin-ajax.php'
    payload = {
        'action': 'aurero',
        'operation': 'getDoctorAvability',
        'doctorId': doctor_id,
        'date': search_date,
        'token': fresh_token,
        'branchID': branch_id
    }
    
    try:
        response_from_site = requests.post(ajax_url, data=payload)
        response_from_site.raise_for_status()
        
        # --- ETAP 4: Tłumacz przekazuje odpowiedź z powrotem do ElevenLabs ---
        print("Dostałem odpowiedź od strony! Odsyłam do ElevenLabs.")
        return response_from_site.json()

    except Exception as e:
        print(f"Błąd w komunikacji z medweed.pl: {e}")
        return jsonify({"error": "Błąd przy zapytaniu do strony medweed.pl"}), 500

# Ta część jest potrzebna, aby Render wiedział jak uruchomić serwer
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)