# TWIC arşivi ve zaman kontrolü doğrulamaları

PGN’ler [The Week in Chess haftalık arşivinden](https://theweekinchess.com/twic) 2 Aralık 2026 tarihinde otomatik indirildi. Girdi dosyalarının özetleri aşağıdadır. Oyun verisi yalnız TWIC’den alındı. Resmî turnuva kaynakları ve TWIC’nin bölüm açıklamaları, kapsanan turların zaman kontrolünü doğrulamak için kullanıldı.

## Doğrulanan klasik bölümler

| Tam TWIC Event etiketi | Oyun tarihleri ve turlar | Doğrulanan zaman kontrolü | Kaynaklar |
|---|---|---|---|
| FIDE Grand Swiss 2025 | 4–15 Eylül 2025, 1–11 | İlk 40 hamle 100 dk, sonraki 20 hamle 50 dk, kalan oyun 15 dk. İlk hamleden +30 sn. | [FIDE turnuva yönetmeliği, 4.3.2](https://handbook.fide.com/files/handbook/Regulations_for_the_FIDE_Grand_Swiss_2025.pdf) · [TWIC 1610](https://theweekinchess.com/html/twic1610.html) |
| ch-USA 2025 | 12–25 Ekim 2025, 1–11 | İlk 40 hamle 90 dk, kalan oyun 30 dk. İlk hamleden +30 sn. | [FIDE, açık bölümün klasik statüsü](https://www.fide.com/2025-u-s-championship-fabiano-caruana-and-carissa-yip-defend-titles/) · [TWIC 1614, açık bölümün zaman kontrolü](https://theweekinchess.com/html/twic1614.html) |
| 88th Tata Steel Masters | 17 Ocak–1 Şubat 2026, 1–13 | İlk 40 hamle 120 dk, kalan oyun 30 dk. 41. hamleden +30 sn. | [Organizatörün 2026 formatı](https://tatasteelchess.com/en/format) · [TWIC 1630, Masters bölümü](https://theweekinchess.com/html/twic1630.html) |
| 8th Prague Masters 2026 | 25 Şubat–6 Mart 2026, 1–9 | İlk 40 hamle 90 dk, kalan oyun 30 dk. İlk hamleden +30 sn. | [Organizatörün Masters takvimi](https://praguechessfestival.com/en/2026/clanek?id=537&idmenu=316) · [TWIC, Masters zaman kontrolü](https://theweekinchess.com/chessnews/events/8th-prague-international-chess-festival-2026) |
| FIDE Candidates 2026 | 29 Mart–16 Nisan 2026, 1–14 | İlk 40 hamle 120 dk, kalan oyun 30 dk. 41. hamleden +30 sn. | [FIDE Candidates, resmî zaman kontrolü](https://candidates2026.fide.com/tpost/jsb6x8gve1-mediterranean-stage-set-for-chess-histor) · [TWIC 1641, açık bölüm](https://theweekinchess.com/html/twic1641.html) |

Seçilen oyunların PGN’inde `TimeControl` boş olduğunda ham alan ve `time_class=unknown` korunur. Satırın klasik uygunluğu, bu tablodaki bölüm, tam etkinlik etiketi, oyun tarihi ve ana turla eşleşmeye dayanır. Aynı arşivlerdeki diğer bölümler veya hızlı zaman kontrolleri kapsama alınmadı.

## İndirilen dosyalar

| Sayı | PGN kaydı | ZIP SHA-256 | PGN SHA-256 |
|---|---:|---|---|
| [1609 ZIP](https://theweekinchess.com/zips/twic1609g.zip) | 5179 | `eebea7e17408ef5c9389a7b02728712eb26f6d44ad147f2b0e577401e0884933` | `4fc8c46f95c7210a064cfa35614ff3b5bb3eebc0055f3c6fa7f0d5fd3e986621` |
| [1610 ZIP](https://theweekinchess.com/zips/twic1610g.zip) | 4643 | `b7c783988f6158fbe398d21b60b4a9e662c8f3366d513b5d5011c650a1d754b8` | `24a9eb06abdfea720c84b130256bd0c3c3c2f94845917fef03f6b1535a1e6974` |
| [1614 ZIP](https://theweekinchess.com/zips/twic1614g.zip) | 5994 | `32a88f4a4157640917e86a48e02cfd876d678ba04807e33d560d052c3d035384` | `b407291f588ec476df2c1ccabdcfd15cba2435b2412b5dd8a5780641a8e21bca` |
| [1615 ZIP](https://theweekinchess.com/zips/twic1615g.zip) | 6590 | `5e66c775967bea9512936a554ca97eaff7da6e4c03cc461b788ef39c6840f83b` | `7d8a21a8c52507fa65fc8b5e4eb844c8db580c5dcce89d13df4961884768b5e7` |
| [1616 ZIP](https://theweekinchess.com/zips/twic1616g.zip) | 6251 | `c4a69317f9ef56541c428d5bc8259062d5e9d58657e8e715dc643d48812e97d5` | `8bbffa84603edb6fff2dc157e9d5ea9ceb840499dc04c4b84d11dc61f74af508` |
| [1628 ZIP](https://theweekinchess.com/zips/twic1628g.zip) | 6014 | `c2c5eab5fdc87973f069eeab7dfdb7df7daca177e9f92f207d4fa399008af7ca` | `9e7281bee69db859720ebeb9796d13fb9b95422a1a091a53505c94bbf51a65fc` |
| [1629 ZIP](https://theweekinchess.com/zips/twic1629g.zip) | 6060 | `0aba8de7c5e50d8a21ef269278e0ff099b4f12e657bf70648eb8128fabfc4e1d` | `619b585541ef3d3b60e849f4304b6378bf57b719feb868d78cf639ac9861aaf6` |
| [1630 ZIP](https://theweekinchess.com/zips/twic1630g.zip) | 7091 | `73aeb2eada1aadfc4267f36ee1025a3d87490e4dcfb6ae1053d5fab768a42961` | `2da76b346a2e9486a261f95528dd7e14eafa9c20d3a61efd6f0adada3d9f76ea` |
| [1634 ZIP](https://theweekinchess.com/zips/twic1634g.zip) | 6475 | `ee71bf8c19d59d2dff065f149e94e398cf62264b56f43f41b5555aced69b05b5` | `f16a07692d3f18790bda414951856f4378db8d2db972beb25c1c8a841a536e4a` |
| [1635 ZIP](https://theweekinchess.com/zips/twic1635g.zip) | 6236 | `cabf13564a6f5a264ca0345ba8ce4b42ef4125b74577c8959c8fcef4a47d7b44` | `a5db2c6925188243f303ca3f33fce06cc217e669f1bdfae575de9b09a56a1375` |
| [1638 ZIP](https://theweekinchess.com/zips/twic1638g.zip) | 6358 | `c765cf16ec9b2dd627f3b99e442713f5a54831ff3f330a18f35c69e889325430` | `c5703af45b61b7c433e769529a7ab8c3e3149cbe022b64df55160c0a34a15560` |
| [1639 ZIP](https://theweekinchess.com/zips/twic1639g.zip) | 8571 | `7104c16011f5267096d12f450eebcee8dfc807c9b21030de2f1eef7a35711457` | `259a0410dfdfeb0006ed738f03b6e9eea974f3f1c9e36116ef01596463109cc7` |
| [1640 ZIP](https://theweekinchess.com/zips/twic1640g.zip) | 5757 | `fde9349e408564c56c25d72775e7c46e7b61b103f8c5e97201002bc0948a2d6b` | `fb08d54ace9a70000ac763f98dadb1c9d0c6ed395ca256a54669ea0e650fbd30` |
| [1641 ZIP](https://theweekinchess.com/zips/twic1641g.zip) | 5667 | `817513a1066a5f74f164d96b04c24cf3ac54f147a631ec3d84a01860ea391d63` | `9f170d0a78431e29c3cb13276638ca4b9ccaea22912148804e3a002d8515f260` |
