def calculate_mbti(answers):
    """
    Menghitung tipe MBTI berdasarkan jawaban user pada 93 pertanyaan.

    Parameter:
    - answers: list of dict, setiap dict berisi:
        {
            'dimension': str, salah satu dari 'I/E', 'S/N', 'T/F', 'J/P'
            'direction': str, salah satu huruf dari dimensi, misal 'I' atau 'E'
            'score': int, nilai jawaban (0=tidak setuju, 1=netral, 2=setuju)
        }

    Return:
    - mbti_type: str, tipe MBTI 4 huruf, misal 'INTJ'
    """

    # Inisialisasi skor untuk tiap huruf MBTI
    scores = {
        'I': 0, 'E': 0,
        'S': 0, 'N': 0,
        'T': 0, 'F': 0,
        'J': 0, 'P': 0
    }

    # Akumulasi skor berdasarkan jawaban
    for ans in answers:
        dim = ans['dimension']  # contoh: 'J/P'
        dir_ = ans['direction']  # contoh: 'J' atau 'P'
        score = ans['score']  # 0,1,2

        # Tambahkan skor ke huruf arah preferensi
        if dir_ in scores:
            scores[dir_] += score
        else:
            # Jika ada data tidak valid, abaikan
            continue

    # Tentukan preferensi tiap dimensi berdasarkan skor
    mbti = ''
    mbti += 'I' if scores['I'] >= scores['E'] else 'E'
    mbti += 'S' if scores['S'] >= scores['N'] else 'N'
    mbti += 'T' if scores['T'] >= scores['F'] else 'F'
    mbti += 'J' if scores['J'] >= scores['P'] else 'P'

    return mbti
