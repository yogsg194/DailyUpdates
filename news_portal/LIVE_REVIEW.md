# Live homepage review, 13 December 2026

Headless Microsoft Edge loaded a loopback Django server using isolated in-memory SQLite, real RSS, real Commons verification and direct publisher image requests. No browser interception or sample rows. The test used a fresh process, then warm-cache search and category requests. Unrelated service keys were disabled for this local run. No deployment was tested.

## Original nine placements

The first four stories were the newest and all came from Wikimedia Diff. The old global Diff photo gate disabled extraction. Featured promoted one story per publisher then took the next newest. Templates emitted the local fallback even without credit. No image CSP, hotlink failure, cached verification failure, or erroneous browser replacement was observed. The fallback was already in the server response.

| Original positions | Story | Evidence and decision |
|---|---|---|
| Hero 1, Featured 1 | [Bridging Heritage and Tech: 80 Newa Manuscript Pages Transcribed at Newa Transcribathon-II (2026)](https://diff.wikimedia.org/2026/12/12/bridging-heritage-and-tech-80-newa-manuscript-pages-transcribed-at-newa-transcribathon-ii-2026/) | Archive Nepal credit, but the license field reads AN_NT 4 with no clear grant. |
| Hero 2, Featured 3 | [Promoting cultural exchange between Peru and New Zealand via Commons across Cultures](https://diff.wikimedia.org/2026/12/12/promoting-cultural-exchange-between-peru-and-new-zealand-via-commons-across-cultures/) | Disabled by the old Diff policy. The lead photograph by Escuela de Nivín now matches a CC BY 4.0 file. |
| Hero 3, Featured 4 | [Voices of the North and Beyond: My Experience at the Ghanaian Languages Wikimedia Meetup 2026 in Tamale](https://diff.wikimedia.org/2026/12/12/voices-of-the-north-and-beyond-my-experience-at-the-ghanaian-languages-wikimedia-meetup-2026-in-tamale/) | Diff lists CC BY-SA 4.0 and Commons lists CC0 for the linked file. Held for review. |
| Hero 4, Featured 5 | [WikiIndaba 2026: Three Days of Knowledge, Sharing and Connections in Abidjan](https://diff.wikimedia.org/2026/12/12/wikiindaba-2026-three-days-of-knowledge-sharing-and-connections-in-abidjan/) | Disabled by the old Diff policy. The Abiba Pauline photo now matches a CC BY-SA 4.0 file. |
| Featured 2 | [Kambai Akau interview](https://globalvoices.org/2026/12/12/qa-meet-kambai-akau-tyap-language-activist/) | The Kambai Akau portrait is marked used with permission. No onward license shown. |

## Updated homepage

38 distinct articles, 15 distinct loaded photos and zero failed image requests. 17 of 28 Global Voices stories and five of ten Diff stories lacked sufficient evidence under this policy. One Diff story had no lead RSS image. All four slides and five ranked thumbnails loaded. Repeated placements count once. All 11 Global Voices approvals from [the earlier article review](PHOTO_REVIEW.md) matched the desktop and mobile DOM by canonical URL and decoded image.

| Desktop route | Stories | Photos |
|---|---:|---:|
| / | 38 | 15 |
| /category/india/ | 23 | 12 |
| /category/international/ | 25 | 8 |
| /category/technology/ | 15 | 1 |
| /?q=Bahubali | 1 | 1 |
| /?q=Transcribathon | 1 | 0 |

## Wikimedia Diff worldwide feed decisions

[Diff editorial guidelines](https://diff.wikimedia.org/editorial-guidelines/) distinguish article and media rights. Checked publisher photo credits, exact image path, and file-level metadata from the Commons API. No site-wide photo permission assumed. Unverified does not mean legally prohibited.

| Article | Finding |
|---|---|
| [Bridging Heritage and Tech: 80 Newa Manuscript Pages Transcribed at Newa Transcribathon-II (2026)](https://diff.wikimedia.org/2026/12/12/bridging-heritage-and-tech-80-newa-manuscript-pages-transcribed-at-newa-transcribathon-ii-2026/) | Archive Nepal credit, but the license field reads AN_NT 4 with no clear grant. |
| [Promoting cultural exchange between Peru and New Zealand via Commons across Cultures](https://diff.wikimedia.org/2026/12/12/promoting-cultural-exchange-between-peru-and-new-zealand-via-commons-across-cultures/) | Disabled by the old Diff policy. The lead photograph by Escuela de Nivín now matches a CC BY 4.0 file. |
| [Voices of the North and Beyond: My Experience at the Ghanaian Languages Wikimedia Meetup 2026 in Tamale](https://diff.wikimedia.org/2026/12/12/voices-of-the-north-and-beyond-my-experience-at-the-ghanaian-languages-wikimedia-meetup-2026-in-tamale/) | Diff lists CC BY-SA 4.0 and Commons lists CC0 for the linked file. Held for review. |
| [WikiIndaba 2026: Three Days of Knowledge, Sharing and Connections in Abidjan](https://diff.wikimedia.org/2026/12/12/wikiindaba-2026-three-days-of-knowledge-sharing-and-connections-in-abidjan/) | Disabled by the old Diff policy. The Abiba Pauline photo now matches a CC BY-SA 4.0 file. |
| [Watching Human Curiosity in Real Time: Inside Wikimedia’s Live Edit Stream](https://diff.wikimedia.org/2026/12/11/watching-human-curiosity-in-real-time-inside-wikimedias-live-edit-stream/) | No lead image in RSS. An Open Graph URL alone is insufficient. |
| [From the Palace to the People: Linking Iragbiji History to Wikipedia via a QR Code-Embedded Heritage Frame](https://diff.wikimedia.org/2026/12/11/from-the-palace-to-the-people-linking-iragbiji-history-to-wikipedia-via-a-qr-code-embedded-heritage-frame/) | No linked Commons file for independent confirmation of the lead photo. |
| [Skyrocketing hardware costs: What this means for the Wikimedia communities in 2027 and beyond](https://diff.wikimedia.org/2026/12/11/skyrocketing-hardware-costs-what-this-means-for-the-wikimedia-communities-in-2027-and-beyond/) | Photo filename ends in 54 but the linked Commons record refers to 63. Special attribution also required. |
| [Bridging the Digital Divide:Dagaare Wikimedia Community Hosts Lexicographical Data Trainig at Wa Teɛgbɛre](https://diff.wikimedia.org/2026/12/11/bridging-the-digital-dividedagaare-wikimedia-community-hosts-lexicographical-data-trainig-at-wa-te%c9%9bgb%c9%9bre/) | Matched Vision L1 and CC BY-SA 4.0. |
| [We brought together the worlds of Wikimedia and research in the CEE Region](https://diff.wikimedia.org/2026/12/11/we-brought-together-the-worlds-of-wikimedia-and-research-in-the-cee-region/) | Diff credits the photographer while Commons lists the institution. Held for attribution review. |
| [Strengthening Ghanaian Language Wikimedia Communities: Lessons and Experiences from the 2026 Meetup in Tamale](https://diff.wikimedia.org/2026/12/11/strengthening-ghanaian-language-wikimedia-communities-lessons-and-experiences-from-the-2026-meetup-in-tamale/) | Matched Sir Amugi and CC0. |

## Individually reviewed Diff images

| Article | Photographer and original file | Rights |
|---|---|---|
| [Mothers in the vegetable garden in Nivín, Peru](https://diff.wikimedia.org/2026/12/12/promoting-cultural-exchange-between-peru-and-new-zealand-via-commons-across-cultures/) | [Escuela de Nivín](https://commons.wikimedia.org/wiki/File:Madres_en_el_huerto_de_hortalizas_de_Niv%C3%ADn.png) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Houssem and Youssef at WikiIndaba in Abidjan](https://diff.wikimedia.org/2026/12/12/wikiindaba-2026-three-days-of-knowledge-sharing-and-connections-in-abidjan/) | [Abiba Pauline](https://commons.wikimedia.org/wiki/File:Jour_1_-_WikiIndaba_2026,_Abidjan_30.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [Dagaare lexicographical data editors](https://diff.wikimedia.org/2026/12/11/bridging-the-digital-dividedagaare-wikimedia-community-hosts-lexicographical-data-trainig-at-wa-te%c9%9bgb%c9%9bre/) | [Vision L1](https://commons.wikimedia.org/wiki/File:Lexicographical_data_participants.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [Ghanaian Languages Wikimedia Community Meetup](https://diff.wikimedia.org/2026/12/11/strengthening-ghanaian-language-wikimedia-communities-lessons-and-experiences-from-the-2026-meetup-in-tamale/) | [Sir Amugi](https://commons.wikimedia.org/wiki/File:Ghanaian_Languages_wikimedia_comminuty_meetup_2026_02.jpg) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| [Dev Jadiya with Baby Globe at Wikimania](https://diff.wikimedia.org/2026/11/28/merci-paris-my-wikimania-2026/) | [Dev Jadiya](https://commons.wikimedia.org/wiki/File:Dev_Jadiya_with_Baby_Globe_at_Wikimania_2026_in_Paris_01.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [Dev Jadiya speaking at WikiConference India in Kochi](https://diff.wikimedia.org/2026/11/13/what-india-still-reads-ten-years-of-indian-language-wikipedias-and-the-readers-we-are-losing/) | [Gangulybiswarup](https://commons.wikimedia.org/wiki/File:Dev_Jadiya_Talks_At_The_Interactive_Session_-_WikiConference_India_2026_-_Kochi_2026-09-03_04481.jpg) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [Faculty and organizers at TISS-G MUN](https://diff.wikimedia.org/2026/09/18/wikimedia-for-safeguarding-indigenous-languages-boli-chetos-approach-to-diplomacy-at-tiss-g-mun/) | [Nskjnv](https://commons.wikimedia.org/wiki/File:Faculty_and_Organizing_team_at_TISS-G_MUN_2026.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| [Iftar in Dhaka, Bangladesh](https://diff.wikimedia.org/2026/09/09/colours-of-celebration-the-winners-of-wiki-loves-bangla-2026/) | [Rakibul Alam Khan (Rakibulalamkhanbd)](https://commons.wikimedia.org/wiki/File:%E0%A6%87%E0%A6%AB%E0%A6%A4%E0%A6%BE%E0%A6%B0,_%E0%A6%B0%E0%A6%AE%E0%A6%9C%E0%A6%BE%E0%A6%A8_%E0%A7%A7%E0%A7%AA%E0%A7%AA%E0%A7%AC,_%E0%A6%AC%E0%A6%BE%E0%A6%AF%E0%A6%BC%E0%A6%A4%E0%A7%81%E0%A6%B2_%E0%A6%AE%E0%A7%8B%E0%A6%95%E0%A6%BE%E0%A6%B0%E0%A6%B0%E0%A6%AE_%E0%A6%9C%E0%A6%BE%E0%A6%A4%E0%A7%80%E0%A6%AF%E0%A6%BC_%E0%A6%AE%E0%A6%B8%E0%A6%9C%E0%A6%BF%E0%A6%A6_(DSCF3361).jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

## Browser captures

| Section | Desktop | Mobile |
|---|---|---|
| Before | [Light](preview/baseline-1440.png) | [Dark](preview/baseline-390.png) |
| Updated | [Light](preview/live-1440.png) | [Dark](preview/live-390.png) |
| Featured | [Light](preview/featured-1440.png) | [Dark](preview/featured-390.png) |
| Latest | [Light](preview/latest-1440.png) | [Dark](preview/latest-390.png) |
| Text-only search | [Light](preview/text-1440.png) | [Dark](preview/text-390.png) |
