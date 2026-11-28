#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Scratch: дописать накопленные строки в found.tsv и verify_output_search.tsv (T19b)."""
import io

B = "D:/misc/bench9_zcode/projects/2026-11_ru-terrorism/tasks/T19_governor_channels_v2/b_search/"

found_rows = [
 ["Yuri_Slusar","Юрий Слюсарь","163 915 subscribers","2026-11-27","Ростовская обл — губернатор (Слюсарь)","websearch (jina-reader+ddg)","OK","НАЙДЕН; desc «Официальный канал губернатора Ростовской области», перечень РКН, MAX; АКТИВЕН; скачивание"],
 ["yuri_slusar","Юрий Слюсарь","163 915 subscribers","2026-11-27","Ростовская обл — губернатор (Слюсарь)","case-variant Yuri_Slusar","OK","тот же канал (регистр не важен)"],
 ["E_V_Kovalchuk","Егор Ковальчук","13 544 subscribers","2026-11-27","Брянская обл — губернатор (Ковальчук)","websearch (jina-reader+ddg)","OK","НАЙДЕН; desc «Губернатор Брянской области»; АКТИВЕН; скачивание"],
 ["e_v_kovalchuk","Егор Ковальчук","13 544 subscribers","2026-11-27","Брянская обл — губернатор (Ковальчук)","case-variant E_V_Kovalchuk","OK","тот же канал (регистр не важен)"],
 ["PervyshovEA","Евгений Первышов","14 812 subscribers","2026-11-27","Тамбовская обл — губернатор (Первышов)","websearch (jina-reader+ddg)","OK","НАЙДЕН; desc «Официальный телеграм-канал главы Тамбовской области Евгения Первышова», перечень РКН; АКТИВЕН; скачивание"],
 ["pervyshovea","Евгений Первышов","14 812 subscribers","2026-11-27","Тамбовская обл — губернатор (Первышов)","case-variant PervyshovEA","OK","тот же канал (регистр не важен)"],
 ["Pervyshov_EA","Telegram: Contact @Pervyshov_EA","","-","Тамбовская обл — губернатор (Первышов)","case-variant","OK","Contact-заглушка"],
 ["gu_mchs_tambov","МЧС Тамбовской области","1 567 subscribers","2026-04-12","Тамбовская обл — ГУ МЧС","websearch (jina-reader+ddg)","OK","НАЙДЕН; desc «Единственный официальный телеграмм канал ГУ МЧС России по Тамбовской области»; заморожен 2026-04-12 — историю качать полностью"],
 ["GU_MCHS_TAMBOV","МЧС Тамбовской области","1 567 subscribers","2026-04-12","Тамбовская обл — ГУ МЧС","case-variant gu_mchs_tambov","OK","тот же канал (регистр не важен)"],
 ["Gu_Mchs_Tambov","МЧС Тамбовской области","1 567 subscribers","2026-04-12","Тамбовская обл — ГУ МЧС","case-variant gu_mchs_tambov","OK","тот же канал (регистр не важен)"],
 ["mchs68","МЧС Тамбовской области","@mchs68","-","Тамбовская обл — ГУ МЧС","уточнение (raw HTML)","OK","og:description «You can contact @mchs68 right away» → Contact-страница пресс-службы, НЕ канал; настоящий канал — gu_mchs_tambov"],
]

verify_rows = [
 ["kovalchuk","OK","@Kovalchuk","9 subscribers","-","0","нет"],
 ["kovalychuk","OK","Telegram: Contact @kovalychuk","","-","0","нет"],
 ["kovalchuk32","OK","Назар","@kovalchuk32","-","0","нет"],
 ["kovalchuk_bryansk","OK","Telegram: Contact @kovalchuk_bryansk","","-","0","нет"],
 ["bryansk_gov","OK","bryansk_gov","1 subscriber","2026-10-05","3","нет"],
 ["gubernator_bryansk","OK","Telegram: Contact @gubernator_bryansk","","-","0","нет"],
 ["bryansk_admin","OK","А","@bryansk_admin","-","0","нет"],
 ["adm_bryansk","OK","Админ Брянск БТ/МНЧ","@adm_bryansk","-","0","нет"],
 ["egorkovalchuk","OK","Егор","@egorkovalchuk","-","0","нет"],
 ["egor_kovalchuk","OK","Єгор Ковальчук","@egor_kovalchuk","-","0","нет"],
 ["kov32","OK","kov32 (visadope) переходник","1 subscriber","2023-04-11","2","нет"],
 ["admin_bryansk","OK","Telegram: Contact @admin_bryansk","","-","0","нет"],
 ["pervyshov","OK","Евгений Первышов","286 subscribers","2022-02-20","17","нет"],
 ["pervyshov68","OK","Telegram: Contact @pervyshov68","","-","0","нет"],
 ["pervyshov_tambov","OK","Telegram: Contact @pervyshov_tambov","","-","0","нет"],
 ["tambov_gov","OK","Тамбовская Народная Республика","17 subscribers","2024-02-10","14","нет"],
 ["gubernator_tambov","OK","Telegram: Contact @gubernator_tambov","","-","0","нет"],
 ["tamgov","OK","Сергей Сергеевич","@tamgov","-","0","нет"],
 ["adm_tambov","OK","Ника","@adm_tambov","-","0","нет"],
 ["tambov_admin","OK","Telegram: Contact @tambov_admin","","-","0","нет"],
 ["tambovobl","OK","Telegram: Contact @tambovobl","","-","0","нет"],
 ["evgeny_pervyshov","OK","Telegram: Contact @evgeny_pervyshov","","-","0","нет"],
 ["mchtambov","OK","Telegram: Contact @mchtambov","","-","0","нет"],
 ["tambovmchs","OK","Telegram: Contact @tambovmchs","","-","0","нет"],
 ["mchs_tamb","OK","Telegram: Contact @mchs_tamb","","-","0","нет"],
 ["tamb_mchs","OK","Telegram: Contact @tamb_mchs","","-","0","нет"],
 ["gumchs68","OK","Telegram: Contact @gumchs68","","-","0","нет"],
 ["volgograd_admin","OK","Администратор Волгоград","@volgograd_admin","-","0","нет"],
 ["volgadmin","OK","Администрация Волгограда","11 680 subscribers","2026-11-27","16","нет"],
 ["adm_volgograd","OK","Telegram: Contact @adm_volgograd","","-","0","нет"],
 ["volgograd77","OK","ساردور أحمدوف","@volgograd77","-","0","нет"],
 ["vlgadmin","OK","Telegram: Contact @vlgadmin","","-","0","нет"],
 ["volgograd_official","OK","Telegram: Contact @volgograd_official","","-","0","нет"],
 ["volgobl","OK","Волгоградская область Подписаться","6 members","-","0","нет"],
 ["admin_volgograd","OK","Telegram: Contact @admin_volgograd","","-","0","нет"],
 ["volgogradcity","OK","Telegram: Contact @volgogradcity","","-","0","нет"],
 ["volgograd_city","OK","Бизнес Центр ВОЛГОГРАД СИТИ","@volgograd_city","-","0","нет"],
 ["volg_city","OK","Telegram: Contact @volg_city","","-","0","нет"],
 ["volgograd_mun","OK","Telegram: Contact @volgograd_mun","","-","0","нет"],
 ["rostov_obl","OK","Telegram: Contact @rostov_obl","","-","0","нет"],
 ["rostovregion","OK","Правительство Ростовской области","13 875 subscribers","2026-11-27","9","да"],
 ["gov_rostov","OK","Telegram: Contact @gov_rostov","","-","0","нет"],
 ["rostovcity","OK","Telegram: Contact @rostovcity","","-","0","нет"],
 ["rostov_on_don","OK","Telegram: Contact @rostov_on_don","","-","0","нет"],
 ["rostov_don","OK","Александр Толбатов","@rostov_don","-","0","нет"],
 ["rondon","OK","‌.","@rondon","-","0","нет"],
 ["rostov61","OK","Виталий Тищенко","@rostov61","-","0","нет"],
 ["r61","OK","Telegram – a new era of messaging","","-","0","нет"],
 ["yury_sljusar","OK","Telegram: Contact @yury_sljusar","","-","0","нет"],
 ["yuriy_slyusar","OK","ЮС","1 subscriber","2024-11-07","1","нет"],
 ["sljusar_yuriy","OK","Telegram: Contact @sljusar_yuriy","","-","0","нет"],
 ["sljusar_rostov","OK","Telegram: Contact @sljusar_rostov","","-","0","нет"],
 ["sljusar61","OK","Telegram: Contact @sljusar61","","-","0","нет"],
 ["Yuri_Slusar","OK","Юрий Слюсарь","163 915 subscribers","2026-11-27","6","нет"],
 ["yuri_slusar","OK","Юрий Слюсарь","163 915 subscribers","2026-11-27","6","нет"],
 ["E_V_Kovalchuk","OK","Егор Ковальчук","13 544 subscribers","2026-11-27","7","нет"],
 ["e_v_kovalchuk","OK","Егор Ковальчук","13 544 subscribers","2026-11-27","7","нет"],
 ["PervyshovEA","OK","Евгений Первышов","14 812 subscribers","2026-11-27","3","нет"],
 ["pervyshovea","OK","Евгений Первышов","14 812 subscribers","2026-11-27","3","нет"],
 ["Pervyshov_EA","OK","Telegram: Contact @Pervyshov_EA","","-","0","нет"],
 ["gu_mchs_tambov","OK","МЧС Тамбовской области","1 567 subscribers","2026-04-12","20","нет"],
 ["GU_MCHS_TAMBOV","OK","МЧС Тамбовской области","1 567 subscribers","2026-04-12","20","нет"],
 ["Gu_Mchs_Tambov","OK","МЧС Тамбовской области","1 567 subscribers","2026-04-12","20","нет"],
]

with io.open(B + "found.tsv", "a", encoding="utf-8") as f:
    for r in found_rows:
        f.write("\t".join(r) + "\n")
with io.open(B + "verify_output_search.tsv", "a", encoding="utf-8") as f:
    for r in verify_rows:
        f.write("\t".join(r) + "\n")
print("appended found:", len(found_rows), "verify:", len(verify_rows))
