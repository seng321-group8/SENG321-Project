# career_advising — Uygulama ve Entegrasyon modülü (Bölüm 6)

Kapsam: **kural tabanlı eşleştirme servisi**, **ofis saati / randevu akışı** ve **e-posta + .ics takvim entegrasyonu**.
Yığın: Django + Django REST Framework (rapordaki 2.1.1 ile aynı; Spring Boot yerine bu seçildi).

## Yapı

```
domain/                   Saf Python, Django'ya bağımlı değil, burada test edildi
  office_hours.py         30 dk dilimleme, çakışma, 14 günlük pencere
  advisor_profile.py      Profil doğrulama (ilgi alanı 1-15, sınıf 1-4, bio)
  matching.py             Puanlama + danışman seçimi
  appointment_rules.py    409/403/400 kuralları + durum makinesi
  ics.py                  RFC 5545 .ics üretici (UTC, kaçışlama, 75 oktet katlama)
  errors.py               Hata sınıfları (HTTP kodlarıyla)
models.py                 Profil, ofis saati, randevu + DB kısıtları
matching_service.py       Eşleştirme: DB'den aday yükle, kuralı uygula, kaydet; danışman değişikliği sonrası yeniden eşleştirme
appointment_service.py    Talep / onay / red / iptal / tamamlandı / gelmedi (transaction + satır kilidi)
notifications.py          E-postalar + .ics eki
integrations.py           Google Meet bağlantısı için kanca (başka modül dolduracak)
views.py, urls.py, serializers.py, exception_handler.py
frontend/AddToCalendarButton.jsx   "Takvime ekle" düğmesi (React + Tailwind)
tests/                    58 saf mantık testi + Django entegrasyon testleri
advisor_service.py        Danışman profili ve ofis saatleri (#128)
```

## Kurulum

1. Projeye ekle: `INSTALLED_APPS += ["rest_framework", "career_advising"]`
2. `REST_FRAMEWORK = {"EXCEPTION_HANDLER": "career_advising.exception_handler.api_exception_handler"}`
3. `path("api/", include("career_advising.urls"))`
4. Ayarlar: `TIME_ZONE = "Europe/Istanbul"`, `USE_TZ = True`, `DEFAULT_FROM_EMAIL`, e-posta backend'i, `FRONTEND_URL`
5. `python manage.py makemigrations career_advising && python manage.py migrate`
6. İsteğe bağlı: `MEET_LINK_PROVIDER = "yol.google_meet.create_link"` (Appointment alıp URL ya da `None` döndüren fonksiyon)

Rol belirleme profil varlığına göre yapılır (`student_profile` / `advisor_profile`); e-posta biçimine göre rol atayan kayıt modülü bu profilleri oluşturmalıdır.
Veritabanı: PostgreSQL (kısmi benzersiz kısıtlar için; SQLite da çalışır).

## Uç noktalar

JSON alanları camelCase'tir (OpenAPI'deki `offersOnline` gibi). **Görüşme türü küçük harf: `"online"` | `"in_person"`.**
Randevu durumları büyük harf: `REQUESTED, CONFIRMED, REJECTED, CANCELLED, COMPLETED, NO_SHOW`.

| Yöntem | Yol | Açıklama |
|---|---|---|
| GET, PUT | `/api/advisors/me/profile/` | `{bio, interestIds[1..15], servedYears[1..4], offersOnline}` (#128). Profil değişince mevcut öğrenci atamaları değişmez |
| GET, POST | `/api/advisors/me/office-hours/` | POST `{start, end}`: 30 dk'nın katı aralık, :00/:30 başlangıç, 30 dk'lık dilimlere bölünür. Çakışma → 409 (hiçbiri eklenmez) |
| DELETE | `/api/advisors/me/office-hours/{id}/` | Yalnızca hiç randevusu olmayan dilim; aksi halde 409 |
| POST | `/api/students/me/matching/` | Danışman ata (zaten atanmışsa değiştirmez) |
| GET | `/api/students/me/advisor/slots/` | Yalnızca kendi danışmanının boş dilimleri, **önümüzdeki 14 gün** |
| POST | `/api/appointments/` | `{slotId, meetingType, location?}` talep gönder (#90) |
| GET | `/api/appointments/` | Kendi randevuları (öğrenci veya danışman) |
| POST | `/api/appointments/{id}/approve/` | `{meetingLink?}` onayla |
| POST | `/api/appointments/{id}/reject/` | Reddet |
| POST | `/api/appointments/{id}/cancel/` | `{reason}` gerekçeli iptal; görüşmeye 30 dk veya daha az kaldıysa 409 |
| POST | `/api/appointments/{id}/complete/`, `/no-show/` | Danışman işaretler (slot bittikten sonra) |
| GET | `/api/appointments/{id}/ics/` | "Takvime ekle" indirmesi (yalnızca onaylı, yalnızca iki taraf) |

Hata biçimi: `{"error": {"code": "SLOT_UNAVAILABLE", "message": "..."}}`

| HTTP | Kod | Ne zaman |
|---|---|---|
| 409 | `SLOT_UNAVAILABLE` | Dilim dolu (talep veya onaylı randevu var) |
| 409 | `ACTIVE_APPOINTMENT_EXISTS` | Öğrencinin zaten aktif (REQUESTED / CONFIRMED) randevusu var |
| 409 | `CANCELLATION_WINDOW_CLOSED` | Görüşmeye 30 dk veya daha az kaldı (başladıysa da), iki taraf için |
| 409 | `ONLINE_NOT_OFFERED` | Danışman `offersOnline = false` iken online talep |
| 409 | `OFFICE_HOUR_OVERLAP` | Danışmanın mevcut ofis saatiyle çakışma |
| 409 | `SLOT_HAS_APPOINTMENTS` | Randevu geçmişi olan dilim silinmek isteniyor |
| 409 | `INVALID_TRANSITION` | Duruma uymayan işlem (ör. iki kez onay) |
| 403 | `NOT_YOUR_ADVISOR`, `ACTOR_NOT_ALLOWED` | Başka danışmanın saati / yetkisiz rol |
| 404 | `NOT_FOUND` | Kayıt yok ya da size ait değil |
| 400 | `SLOT_IN_PAST`, `INVALID_MEETING_TYPE`, `REASON_REQUIRED`, `MEETING_LINK_REQUIRED`, `INVALID_OFFICE_HOUR`, `INVALID_ADVISOR_PROFILE`, `VALIDATION_ERROR` | Geçersiz girdi |

## Önemli tasarım kararları

- **Eşleştirme formülü** birebir spesifikasyondaki gibidir. Not ortalaması girdide **yoktur**, puanı etkileyemez. Eşitlikte az öğrencisi olan, o da eşitse en küçük danışman id'si seçilir (aynı girdi, aynı sonuç).
- **Aktif randevu = Talep edildi veya Onaylandı.** Bekleyen talep dilimi kilitler ve öğrencinin tek aktif randevu hakkını kullanır. Reddedilen / iptal edilen randevu dilimi serbest bırakır.
- **Eşzamanlılık:** satır kilitleri + iki kısmi benzersiz DB kısıtı (`slot`, `student`). Aynı anda gelen iki istekten yalnızca biri başarılı olur, diğeri 409 alır.
- **E-postalar:** talepte danışmana .ics'siz bildirim gider. Onayda hem öğrenciye hem danışmana `METHOD:REQUEST` .ics gider. Onaylı randevu iptalinde `METHOD:CANCEL` .ics gider (takvimden siler). Mail gönderimi `on_commit` içindedir; SMTP hatası randevuyu geri almaz.
- **Danışman değişikliği (FR-26/27):** `matching_service.reassign_after_change_approval(student_profile_id)` onay modülünden çağrılır. Mevcut danışman hariç tutulur. Başka uygun danışman yoksa öğrenci mevcut danışmanında kalır ve hiçbir randevu iptal edilmez. Varsa eski danışmanla gelecekteki aktif randevular iptal edilir, iki tarafa e-posta gider. Eski danışman, **yalnızca gerçekten yeni danışman bulunursa** o öğrenci için kalıcı olarak hariç tutulur (**ekip onayı gereken varsayım**).

## Varsayımlar (ekiple teyit edin)

- **Alan adları ve hata kodları** OpenAPI'deki isimlerle birebir kontrol edilmeli (`slotId`, `meetingType`, `interestIds`, `servedYears`, `start`/`end`, kod adları). Hepsi `serializers.py` ve `domain/errors.py` içinde tek yerde.
- Hizmet verilen sınıflar **1-4**, ilgi alanı **1-15** (görev metninde "14" ve "15" yazıyordu).
- Tanıtım yazısı (`bio`) en fazla **1000** karakter; tek seferde en fazla **12 saatlik** ofis saati eklenebilir.
- `offersOnline` varsayılanı **false**: danışman açmadan online talep alınmaz (409).
- Kontenjan varsayılanı **20**. "Mevcut öğrenci sayısının altına inemez" kuralı yönetici API'sinde uygulanacak (bu pakette yok).

## Kararı bekleyen / yapılmayan işler

- **[KARAR]** Yanıtlanmayan talebin otomatik düşme süresi ve randevu hatırlatması: yapılmadı.
- E-posta için yeniden deneme / outbox (NFR-05): yok; hata yalnızca loglanır. Üretimde Celery veya outbox tablosu önerilir.
- Google OAuth ve Meet bağlantısı üretimi bu modülde yok; `integrations.py` kancası hazır.

## Testler

```
# saf mantık (Django gerekmez), kök dizinden:
python -m unittest discover -s career_advising/tests -t .
# Django entegrasyonu (proje içinde):
python manage.py test career_advising
```
