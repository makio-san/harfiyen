"""Yapay isteklerin konuları ve yazı türleri.

Her konu satırı: ``konu|anahtar1,anahtar2,anahtar3``. Konu yalın hâlde yazılır; kalıplar yalın hâlle
çalışan edatlar kullanır ("... hakkında", "... konusunda"). Anahtar kelimeler, o konuda yazan birinin
doğal olarak kullanacağı kelimelerdir; kelime kurallarında (geçsin, şu kadar geçsin) kullanılır.

Konular üç sete sırayla dağıtılır (bkz. ``split_of``): bir konu yalnızca bir sette bulunur.
"""

from __future__ import annotations

FORMS = (
    "{S} hakkında kısa bir bilgilendirme yazısı yaz.",
    "{S} hakkında bir blog yazısı yaz.",
    "{S} konusunda bir arkadaşına tavsiye veren bir mektup yaz.",
    "{S} üzerine kısa bir deneme yaz.",
    "{S} hakkında bir okul gazetesi için haber yaz.",
    "{S} konusunu on yaşındaki bir çocuğa anlat.",
    "{S} hakkında bir konuşma metni hazırla.",
    "{S} ile ilgili sık sorulan soruları ve cevaplarını yaz.",
    "{S} hakkında bir sosyal medya paylaşımı yaz.",
    "{S} konusunda yeni başlayanlar için bir rehber yaz.",
    "{S} hakkında kısa bir hikâye yaz.",
    "{S} hakkında bir radyo programı için kısa bir metin yaz.",
)

_RAW = """
sabah yürüyüşü|yürüyüş,sabah,sağlık
ev yapımı ekmek|ekmek,hamur,fırın
balkon bahçeciliği|saksı,toprak,bitki
çay demleme|çay,demlik,bardak
türk kahvesi|kahve,cezve,köpük
kitap okuma alışkanlığı|kitap,okuma,alışkanlık
uzaktan çalışma|ofis,toplantı,verimlilik
toplu taşıma|otobüs,metro,yolcu
bisiklet kullanımı|bisiklet,pedal,kask
geri dönüşüm|atık,plastik,cam
su tasarrufu|su,musluk,tasarruf
enerji tasarrufu|elektrik,fatura,ampul
sokak hayvanları|kedi,köpek,mama
kedi bakımı|kedi,mama,veteriner
köpek eğitimi|köpek,ödül,komut
akvaryum balıkları|akvaryum,balık,filtre
kuş gözlemciliği|kuş,dürbün,göç
arıcılık|arı,bal,kovan
zeytin hasadı|zeytin,hasat,yağ
üzüm bağları|üzüm,bağ,asma
fındık üretimi|fındık,bahçe,hasat
çay tarımı|çay,yaprak,yamaç
pamuk tarlaları|pamuk,tarla,sulama
organik tarım|toprak,gübre,ürün
köy pazarları|pazar,tezgâh,sebze
mahalle bakkalı|bakkal,müşteri,veresiye
semt kütüphanesi|kütüphane,kitap,okuyucu
müze ziyareti|müze,sergi,eser
tiyatro oyunu izlemek|sahne,oyuncu,perde
sinema kültürü|film,salon,yönetmen
belgesel izlemek|belgesel,doğa,anlatım
türk halk müziği|türkü,saz,ozan
bağlama çalmak|bağlama,tel,mızrap
piyano dersleri|piyano,nota,tuş
koro çalışmaları|koro,ses,şef
halk oyunları|oyun,ekip,ritim
ebru sanatı|ebru,boya,kâğıt
hat sanatı|kalem,mürekkep,yazı
çini sanatı|çini,desen,fırın
halı dokuma|halı,ilmek,tezgâh
el örgüsü|yün,şiş,ilmek
ahşap oymacılığı|ahşap,keski,motif
seramik yapımı|çamur,çark,sır
fotoğraf çekmek|fotoğraf,ışık,kadraj
günlük tutmak|günlük,sayfa,düşünce
mektup yazmak|mektup,zarf,pul
şiir okumak|şiir,dize,şair
masal anlatmak|masal,dinleyici,kahraman
bulmaca çözmek|bulmaca,ipucu,kelime
satranç oynamak|satranç,hamle,tahta
tavla oynamak|tavla,zar,pul
kutu oyunları|oyun,kart,kural
yüzme öğrenmek|havuz,kulaç,nefes
dağ yürüyüşü|patika,zirve,çanta
kamp yapmak|çadır,ateş,orman
balık tutmak|olta,yem,kıyı
yelken sporu|yelken,rüzgâr,tekne
kürek sporu|kürek,tekne,takım
okçuluk|ok,yay,hedef
güreş|güreş,minder,pehlivan
voleybol|file,servis,takım
basketbol|pota,top,ribaund
masa tenisi|raket,masa,top
koşu antrenmanı|koşu,tempo,ayakkabı
esneme hareketleri|kas,esneme,nefes
uyku düzeni|uyku,yatak,saat
dengeli beslenme|sebze,protein,öğün
kahvaltı kültürü|kahvaltı,peynir,zeytin
ev yemekleri|tencere,tarif,sofra
zeytinyağlı yemekler|zeytinyağı,sebze,limon
çorba çeşitleri|çorba,kaşık,mercimek
turşu kurmak|turşu,kavanoz,sirke
reçel yapmak|reçel,meyve,şeker
yoğurt mayalamak|yoğurt,süt,maya
baharat kullanımı|baharat,biber,kimyon
mevsim meyveleri|meyve,mevsim,vitamin
mutfak hijyeni|mutfak,temizlik,bulaşık
yemek artıklarını değerlendirmek|artık,yemek,israf
alışveriş listesi hazırlamak|liste,market,bütçe
aile bütçesi|bütçe,gelir,gider
tasarruf alışkanlıkları|birikim,harcama,hedef
ikinci el alışveriş|eşya,fiyat,satıcı
ev taşımak|koli,nakliye,eşya
ev temizliği|toz,süpürge,düzen
küçük ev tamiratları|tornavida,vida,musluk
ev bitkileri|saksı,yaprak,sulama
kış hazırlıkları|kış,soba,yalıtım
bahar temizliği|bahar,pencere,düzen
komşuluk ilişkileri|komşu,selam,yardım
misafir ağırlamak|misafir,ikram,sofra
bayram ziyaretleri|bayram,ziyaret,şeker
düğün gelenekleri|düğün,davet,gelenek
doğum günü kutlamaları|pasta,hediye,davet
okul öncesi eğitim|çocuk,oyun,öğretmen
ödev alışkanlığı|ödev,masa,plan
sınav hazırlığı|sınav,tekrar,program
yabancı dil öğrenmek|kelime,pratik,dil
not tutma teknikleri|not,defter,başlık
zaman yönetimi|zaman,plan,öncelik
grup çalışması|grup,görev,iletişim
sunum hazırlamak|sunum,slayt,dinleyici
öğretmenlik mesleği|öğretmen,sınıf,öğrenci
hemşirelik mesleği|hemşire,hasta,nöbet
itfaiyecilik|itfaiye,yangın,hortum
çiftçilik|çiftçi,tarla,traktör
fırıncılık|fırın,hamur,ekmek
marangozluk|marangoz,tahta,testere
terzilik|terzi,kumaş,dikiş
kütüphanecilik|kütüphane,katalog,raf
gazetecilik|haber,kaynak,muhabir
çevirmenlik|çeviri,metin,dil
rehberlik mesleği|rehber,tur,ziyaretçi
gönüllü çalışmalar|gönüllü,dernek,destek
kan bağışı|kan,bağış,hastane
ilk yardım bilgisi|yara,sargı,ambulans
deprem hazırlığı|deprem,çanta,toplanma
yangın güvenliği|yangın,alarm,çıkış
trafik kuralları|trafik,ışık,yaya
emniyet kemeri kullanımı|kemer,araç,güvenlik
yaya geçitleri|yaya,geçit,sürücü
şehir parkları|park,bank,ağaç
çocuk oyun alanları|salıncak,kaydırak,çocuk
sahil temizliği|sahil,çöp,gönüllü
orman yangınları|orman,yangın,rüzgâr
ağaç dikmek|fidan,toprak,çukur
sulak alanlar|göl,kuş,sazlık
kuraklık|yağış,baraj,kuraklık
hava kirliliği|hava,duman,filtre
gürültü kirliliği|gürültü,ses,kulak
ışık kirliliği|ışık,gökyüzü,yıldız
yıldız gözlemi|yıldız,teleskop,gökyüzü
ay tutulması|ay,gölge,gözlem
mevsimlerin oluşumu|mevsim,eksen,güneş
gökkuşağı|gökkuşağı,yağmur,renk
volkanlar|volkan,lav,krater
mağaralar|mağara,sarkıt,yarasa
göçmen kuşlar|kuş,göç,rota
deniz kaplumbağaları|kaplumbağa,kumsal,yumurta
yunuslar|yunus,deniz,sürü
arıların yaşamı|arı,çiçek,polen
karıncalar|karınca,yuva,koloni
kelebekler|kelebek,kanat,tırtıl
endemik bitkiler|bitki,tür,koruma
şifalı otlar|ot,çay,kurutma
mantar toplamak|mantar,orman,sepet
tohum saklamak|tohum,kavanoz,ekim
kompost yapmak|kompost,atık,toprak
yağmur suyu toplamak|yağmur,depo,sulama
güneş enerjisi|güneş,panel,enerji
rüzgâr enerjisi|rüzgâr,türbin,enerji
elektrikli arabalar|batarya,şarj,araç
akıllı telefon kullanımı|telefon,ekran,uygulama
çevrim içi alışveriş|sipariş,kargo,sepet
parola güvenliği|parola,hesap,güvenlik
sosyal medya alışkanlıkları|paylaşım,takipçi,ekran
çocuklar ve ekran süresi|ekran,çocuk,süre
çevrim içi dersler|ders,kamera,ödev
kodlama öğrenmek|kod,hata,program
robot yapmak|robot,motor,sensör
üç boyutlu yazıcılar|yazıcı,model,katman
dijital fotoğraf arşivi|fotoğraf,klasör,yedek
e-posta yazma kuralları|e-posta,konu,ek
veri yedekleme|yedek,disk,dosya
açık kaynak yazılım|yazılım,topluluk,lisans
sesli kitaplar|kitap,ses,dinleme
podcast dinlemek|podcast,bölüm,konuk
radyo yayıncılığı|radyo,yayın,dinleyici
gazete okumak|gazete,haber,köşe
çocuk dergileri|dergi,çocuk,resim
çizgi romanlar|çizgi,kare,kahraman
kukla tiyatrosu|kukla,sahne,çocuk
gölge oyunu|perde,gölge,figür
meddah geleneği|meddah,hikâye,taklit
nasreddin Hoca fıkraları|fıkra,hoca,eşek
atasözleri|atasözü,anlam,öğüt
tekerlemeler|tekerleme,ses,hız
ninniler|ninni,bebek,uyku
bilmeceler|bilmece,cevap,ipucu
yöresel şiveler|şive,kelime,yöre
el yazısı|kalem,harf,defter
imla kuralları|imla,nokta,harf
sözlük kullanmak|sözlük,kelime,anlam
kitap kulüpleri|kulüp,kitap,tartışma
okuma listesi hazırlamak|liste,kitap,tür
sahaf gezmek|sahaf,kitap,raf
kırtasiye alışverişi|defter,kalem,silgi
okul kantinleri|kantin,tost,sıra
okul gezileri|gezi,otobüs,öğretmen
bilim fuarları|proje,deney,jüri
laboratuvar güvenliği|deney,gözlük,eldiven
basit fizik deneyleri|deney,kuvvet,ölçüm
mutfakta kimya|karbonat,sirke,tepkime
harita okumak|harita,ölçek,yön
pusula kullanmak|pusula,kuzey,ibre
tren yolculuğu|tren,istasyon,vagon
vapur yolculuğu|vapur,iskele,martı
uzun otobüs yolculukları|otobüs,mola,koltuk
ilk uçak yolculuğu|uçak,bilet,kalkış
bavul hazırlamak|bavul,kıyafet,liste
hafta sonu gezisi|gezi,rota,konaklama
müze kart kullanımı|müze,kart,giriş
antik kentler|kent,kalıntı,tiyatro
kervansaraylar|kervansaray,yol,tüccar
tarihi köprüler|köprü,kemer,nehir
deniz fenerleri|fener,ışık,gemi
kapalı çarşılar|çarşı,dükkân,pazarlık
hamam kültürü|hamam,kese,göbek taşı
kaplıcalar|kaplıca,su,sıcaklık
yaylalar|yayla,çadır,serinlik
kış sporları|kayak,pist,kar
kar yağışı|kar,yol,atkı
sis ve ulaşım|sis,görüş,sürücü
fırtına hazırlığı|fırtına,çatı,uyarı
sel önlemleri|sel,dere,set
güneşten korunma|güneş,krem,şapka
mevsim geçişleri|mevsim,kıyafet,bağışıklık
el yıkama alışkanlığı|sabun,el,mikrop
diş sağlığı|diş,fırça,macun
göz sağlığı|göz,ekran,gözlük
duruş bozuklukları|omurga,sandalye,duruş
su içme alışkanlığı|su,bardak,şişe
stresle başa çıkmak|stres,nefes,mola
hobi edinmek|hobi,zaman,keyif
emeklilik planları|emekli,birikim,hobi
kuşaklar arası iletişim|dede,torun,sohbet
kardeş ilişkileri|kardeş,paylaşım,oyun
arkadaşlık|arkadaş,güven,destek
empati kurmak|empati,duygu,dinleme
teşekkür etmek|teşekkür,nezaket,söz
özür dilemek|özür,hata,telafi
sabırlı olmak|sabır,bekleme,sakinlik
dürüstlük|dürüstlük,söz,güven
sorumluluk almak|görev,sorumluluk,takip
çocuklara harçlık vermek|harçlık,kumbara,harcama
ilk iş görüşmesi|görüşme,özgeçmiş,soru
staj deneyimi|staj,ofis,öğrenme
küçük işletme açmak|dükkân,müşteri,kira
el emeği ürün satmak|ürün,tezgâh,sipariş
kooperatifler|kooperatif,üye,ürün
yerel üreticiyi desteklemek|üretici,pazar,ürün
"""


def _parse(raw: str) -> tuple[tuple[str, tuple[str, ...]], ...]:
    out = []
    for line in raw.strip().splitlines():
        subject, kws = line.split("|")
        out.append((subject.strip(), tuple(k.strip() for k in kws.split(","))))
    return tuple(out)


SUBJECTS = _parse(_RAW)


def split_of(index: int) -> str:
    """Konunun seti: her 12 konudan 3'ü ``heldout``, 1'i ``dev``, 8'i ``train``."""
    r = index % 12
    if r < 3:
        return "heldout"
    return "dev" if r == 3 else "train"
