"""
Fortune 500 companies (2026) and their main websites.

Source: us500.com's 2026 Fortune 500 list (471 companies published there).
Fortune's own full ranking is behind its paywall, so ranks below ~100 may differ
slightly from Fortune's site. Format: rank|company|website domain
The bot finds each company's careers page and job system from the domain.
If a company's careers page is somewhere unusual, add it to CAREERS_URL_OVERRIDES.
"""

F500_RAW = """
1|Amazon|amazon.jobs
2|Walmart|careers.walmart.com
3|UnitedHealth Group|careers.unitedhealthgroup.com
4|Apple|jobs.apple.com
5|Alphabet (Google)|google.com
6|CVS Health|cvshealth.com
7|Berkshire Hathaway|berkshirehathaway.com
8|McKesson|mckesson.com
9|ExxonMobil|exxonmobil.com
10|Cencora|cencora.com
11|Microsoft|microsoft.com
12|JPMorgan Chase|jpmorganchase.com
13|Costco Wholesale|costco.com
14|The Cigna Group|thecignagroup.com
15|Cardinal Health|cardinalhealth.com
16|Nvidia|nvidia.com
17|Meta Platforms|metacareers.com
18|Elevance Health|elevancehealth.com
19|Centene|centene.com
20|Bank of America|bankofamerica.com
21|Chevron|chevron.com
22|Ford Motor|ford.com
23|General Motors|gm.com
24|Citigroup|citigroup.com
25|Home Depot|homedepot.com
26|Fannie Mae|fanniemae.com
27|Kroger|kroger.com
28|Verizon|verizon.com
29|Phillips 66|phillips66.com
30|Marathon Petroleum|marathonpetroleum.com
31|StoneX Group|stonex.com
32|Freddie Mac|freddiemac.com
33|Humana|humana.com
34|AT&T|att.com
35|Goldman Sachs|goldmansachs.com
36|Comcast|comcastcorporation.com
37|Wells Fargo|wellsfargo.com
38|Morgan Stanley|morganstanley.com
39|Valero Energy|valero.com
40|Dell Technologies|dell.com
41|Target|target.com
42|Tesla|tesla.com
43|Walt Disney|disney.com
44|Johnson & Johnson|jnj.com
45|PepsiCo|pepsico.com
46|Boeing|boeing.com
47|UPS|ups.com
48|RTX|rtx.com
49|FedEx|fedex.com
50|Progressive|progressive.com
51|Lowe's|lowes.com
52|Energy Transfer|energytransfer.com
53|Procter & Gamble|pg.com
54|Sysco|sysco.com
55|American Express|americanexpress.com
56|Albertsons|albertsonscompanies.com
57|Archer Daniels Midland|adm.com
58|MetLife|metlife.com
59|HCA Healthcare|hcahealthcare.com
60|Lockheed Martin|lockheedmartin.com
61|Capital One|capitalone.com
62|Allstate|allstate.com
63|Caterpillar|caterpillar.com
64|IBM|ibm.com
65|Eli Lilly|lilly.com
66|Merck|merck.com
67|Broadcom|broadcom.com
68|Delta Air Lines|delta.com
69|Pfizer|pfizer.com
70|TD Synnex|tdsynnex.com
71|ConocoPhillips|conocophillips.com
72|Galaxy Digital|galaxy.com
73|AbbVie|abbvie.com
74|Prudential Financial|prudential.com
75|TJX|tjx.com
76|Performance Food Group|pfgc.com
77|United Airlines|united.com
78|Oracle|oracle.com
79|Cisco Systems|cisco.com
80|HP|hp.com
81|Charter Communications|spectrum.com
82|American Airlines|aa.com
83|Tyson Foods|tysonfoods.com
84|Intel|intel.com
85|Enterprise Products Partners|enterpriseproducts.com
86|Ingram Micro|ingrammicro.com
87|General Dynamics|gd.com
88|Uber Technologies|uber.com
89|Travelers|travelers.com
90|Bristol-Myers Squibb|bms.com
91|Coca-Cola|coca-colacompany.com
92|Nike|nike.com
93|GE Aerospace|geaerospace.com
94|Deere|deere.com
95|Plains GP Holdings|plains.com
96|Molina Healthcare|molinahealthcare.com
97|Netflix|netflix.com
98|Thermo Fisher Scientific|thermofisher.com
99|Abbott Laboratories|abbott.com
100|Qualcomm|qualcomm.com
101|U.S. Bancorp|usbank.com
102|Dollar General|dollargeneral.com
103|Northrop Grumman|northropgrumman.com
104|Best Buy|bestbuy.com
105|Salesforce|salesforce.com
106|BNY|bny.com
107|Honeywell|honeywell.com
108|Philip Morris International|pmi.com
109|CBRE Group|cbre.com
110|Visa|visa.com
111|Dow|dow.com
112|US Foods|usfoods.com
113|Mondelez International|mondelezinternational.com
114|Lithia Motors|lithia.com
115|GE Vernova|gevernova.com
116|Micron Technology|micron.com
117|Warner Bros. Discovery|wbd.com
118|Starbucks|starbucks.com
119|World Kinect|world-kinect.com
120|Amgen|amgen.com
121|AMD|amd.com
122|Coupang|coupang.com
123|Hewlett Packard Enterprise|hpe.com
124|D.R. Horton|drhorton.com
125|Lennar|lennar.com
126|PNC Financial Services|pnc.com
127|Cummins|cummins.com
128|Oneok|oneok.com
129|PayPal|paypal.com
130|Mastercard|mastercard.com
131|Nucor|nucor.com
132|Apollo Global Management|apollo.com
133|Penske Automotive Group|penskeautomotive.com
134|Duke Energy|duke-energy.com
135|United Natural Foods|unfi.com
136|Ferguson Enterprises|ferguson.com
137|Arrow Electronics|arrow.com
138|NRG Energy|nrg.com
139|Truist Financial|truist.com
140|Jabil|jabil.com
141|Southern Company|southerncompany.com
142|Gilead Sciences|gilead.com
143|PBF Energy|pbfenergy.com
144|Paramount Skydance|paramount.com
145|KKR|kkr.com
146|Quanta Services|quantaservices.com
147|Paccar|paccar.com
148|Medline|medline.com
149|Applied Materials|appliedmaterials.com
150|Hartford Insurance Group|thehartford.com
151|CarMax|carmax.com
152|Southwest Airlines|southwest.com
153|Baker Hughes|bakerhughes.com
154|Charles Schwab|schwab.com
155|AutoNation|autonation.com
156|NextEra Energy|nexteraenergy.com
157|Marsh McLennan|marshmclennan.com
158|Booking Holdings|bookingholdings.com
159|McDonald's|mcdonalds.com
160|HF Sinclair|hfsinclair.com
161|AIG|aig.com
162|Occidental Petroleum|oxy.com
163|Marriott International|marriott.com
164|JLL|jll.com
165|International Paper|internationalpaper.com
166|Freeport-McMoRan|fcx.com
167|Constellation Energy|constellationenergy.com
168|Waste Management|wm.com
169|Live Nation Entertainment|livenationentertainment.com
170|Stryker|stryker.com
171|Dollar Tree|dollartree.com
172|3M|3m.com
173|Kraft Heinz|kraftheinzcompany.com
174|PG&E|pge.com
175|Danaher|danaher.com
176|Union Pacific|up.com
177|Genuine Parts|genpt.com
178|Exelon|exeloncorp.com
179|BlackRock|blackrock.com
180|Block|block.xyz
181|Adobe|adobe.com
182|Reinsurance Group of America|rgare.com
183|Sherwin-Williams|sherwin-williams.com
184|WESCO International|wesco.com
185|Lear|lear.com
186|Synchrony|synchrony.com
187|Amphenol|amphenol.com
188|Ross Stores|rossstores.com
189|Newmont|newmont.com
190|EOG Resources|eogresources.com
191|State Street|statestreet.com
192|Macy's|macysinc.com
193|Group 1 Automotive|group1auto.com
194|CDW|cdw.com
195|Avnet|avnet.com
196|Halliburton|halliburton.com
197|Super Micro Computer|supermicro.com
198|American Electric Power|aep.com
199|L3Harris Technologies|l3harris.com
200|Becton Dickinson|bd.com
201|Carrier Global|carrier.com
202|BJ's Wholesale Club|bjs.com
203|Tenet Healthcare|tenethealth.com
204|Fiserv|fiserv.com
205|Cognizant|cognizant.com
206|GE HealthCare|gehealthcare.com
207|ADP|adp.com
208|Colgate-Palmolive|colgatepalmolive.com
209|Carvana|carvana.com
210|Altria Group|altria.com
211|Boston Scientific|bostonscientific.com
212|Cheniere Energy|cheniere.com
213|Parker-Hannifin|parker.com
214|Kimberly-Clark|kimberly-clark.com
215|General Mills|generalmills.com
216|Edison International|edison.com
217|AutoZone|autozone.com
218|Ameriprise Financial|ameriprise.com
219|Intuit|intuit.com
220|Cleveland-Cliffs|clevelandcliffs.com
221|Global Partners|globalp.com
222|Aramark|aramark.com
223|Corebridge Financial|corebridgefinancial.com
224|Loews|loews.com
225|Lam Research|lamresearch.com
226|Goodyear Tire & Rubber|goodyear.com
227|Lincoln Financial|lincolnfinancial.com
228|Steel Dynamics|steeldynamics.com
229|Emerson Electric|emerson.com
230|Asbury Automotive Group|asburyauto.com
231|ManpowerGroup|manpowergroup.com
232|W.W. Grainger|grainger.com
233|O'Reilly Automotive|oreillyauto.com
234|Vistra|vistracorp.com
235|Texas Instruments|ti.com
236|MGM Resorts International|mgmresorts.com
237|Corteva|corteva.com
238|Universal Health Services|uhs.com
239|PulteGroup|pultegroup.com
240|Omnicom Group|omnicomgroup.com
241|Dick's Sporting Goods|dickssportinggoods.com
242|Devon Energy|devonenergy.com
243|Leidos|leidos.com
244|Aflac|aflac.com
245|Targa Resources|targaresources.com
246|Murphy USA|murphyusa.com
247|LPL Financial|lpl.com
248|EMCOR Group|emcorgroup.com
249|Kinder Morgan|kindermorgan.com
250|Consolidated Edison|conedison.com
251|Keurig Dr Pepper|keurigdrpepper.com
252|Republic Services|republicservices.com
253|Markel Group|markel.com
254|Dominion Energy|dominionenergy.com
255|IQVIA|iqvia.com
256|Fox Corporation|foxcorporation.com
257|AECOM|aecom.com
258|C.H. Robinson|chrobinson.com
259|BitGo Holdings|bitgo.com
260|United Rentals|unitedrentals.com
261|Ecolab|ecolab.com
262|Illinois Tool Works|itw.com
263|Casey's General Stores|caseys.com
264|Raymond James Financial|raymondjames.com
265|PPG Industries|ppg.com
266|DTE Energy|dteenergy.com
267|Corning|corning.com
268|Principal Financial|principal.com
269|Kohl's|kohls.com
270|Tractor Supply|tractorsupply.com
271|Whirlpool|whirlpoolcorp.com
272|Fluor|fluor.com
273|Gap|gapinc.com
274|S&P Global|spglobal.com
275|Ally Financial|ally.com
276|Builders FirstSource|bldr.com
277|Sonic Automotive|sonicautomotive.com
278|Stanley Black & Decker|stanleyblackanddecker.com
279|Kenvue|kenvue.com
280|Kyndryl|kyndryl.com
281|Diamondback Energy|diamondbackenergy.com
282|EchoStar|echostar.com
283|Textron|textron.com
284|Expedia Group|expediagroup.com
285|W.R. Berkley|berkley.com
286|Xcel Energy|xcelenergy.com
287|FirstEnergy|firstenergycorp.com
288|First Citizens BancShares|firstcitizens.com
289|Blackstone|blackstone.com
290|Fidelity National Financial|fnf.com
291|Otis Worldwide|otis.com
292|Amentum|amentum.com
293|Regeneron Pharmaceuticals|regeneron.com
294|Estee Lauder|elcompanies.com
295|BorgWarner|borgwarner.com
296|Northern Trust|northerntrust.com
297|Viatris|viatris.com
298|MasTec|mastec.com
299|Reliance|reliance.com
300|Alaska Air Group|alaskaair.com
301|BrightSpring Health Services|brightspringhealth.com
302|CSX|csx.com
303|LKQ|lkqcorp.com
304|Labcorp|labcorp.com
305|Arthur J. Gallagher|ajg.com
306|Venture Global|venturegloballng.com
307|DoorDash|doordash.com
308|Sempra|sempra.com
309|DaVita|davita.com
310|Eversource Energy|eversource.com
311|ServiceNow|servicenow.com
312|M&T Bank|mtb.com
313|Henry Schein|henryschein.com
314|GXO Logistics|gxo.com
315|Ball|ball.com
316|Unum Group|unum.com
317|Las Vegas Sands|sands.com
318|Entergy|entergy.com
319|Fifth Third Bancorp|53.com
320|DXC Technology|dxc.com
321|Alcoa|alcoa.com
322|Assurant|assurant.com
323|Ryder System|ryder.com
324|Intercontinental Exchange|ice.com
325|Cincinnati Financial|cinfin.com
326|Chewy|chewy.com
327|Community Health Systems|chs.net
328|Huntington Bancshares|huntington.com
329|Huntington Ingalls Industries|hii.com
330|Wayfair|wayfair.com
331|Lumen Technologies|lumen.com
332|Ulta Beauty|ulta.com
333|Crown Holdings|crowncork.com
334|Airbnb|airbnb.com
335|AES|aes.com
336|Norfolk Southern|norfolksouthern.com
337|PSEG|pseg.com
338|KLA|kla.com
339|Expand Energy|expandenergy.com
340|Hormel Foods|hormelfoods.com
341|Darden Restaurants|darden.com
342|Citizens Financial Group|citizensbank.com
343|Mosaic|mosaicco.com
344|Hilton Worldwide|hilton.com
345|Air Products & Chemicals|airproducts.com
346|Jacobs Solutions|jacobs.com
347|Vertex Pharmaceuticals|vrtx.com
348|J.B. Hunt Transport Services|jbhunt.com
349|Booz Allen Hamilton|boozallen.com
350|Williams|williams.com
351|Chipotle Mexican Grill|chipotle.com
352|Yum China Holdings|yumchina.com
353|Oscar Health|hioscar.com
354|Hershey|thehersheycompany.com
355|Motorola Solutions|motorolasolutions.com
356|Equitable Holdings|equitable.com
357|Avis Budget Group|avisbudgetgroup.com
358|Conagra Brands|conagrabrands.com
359|Baxter International|baxter.com
360|Burlington Stores|burlington.com
361|Caesars Entertainment|caesars.com
362|Owens Corning|owenscorning.com
363|KeyCorp|key.com
364|Westlake|westlake.com
365|Wabtec|wabteccorp.com
366|Molson Coors Beverage|molsoncoors.com
367|Lululemon Athletica|lululemon.com
368|eBay|ebayinc.com
369|Expeditors International|expeditors.com
370|Quest Diagnostics|questdiagnostics.com
371|Analog Devices|analog.com
372|Andersons|andersonsinc.com
373|Gold.com|gold.com
374|Toll Brothers|tollbrothers.com
375|International Flavors & Fragrances|iff.com
376|Welltower|welltower.com
377|Jefferies Financial Group|jefferies.com
378|Autoliv|autoliv.com
379|Mohawk Industries|mohawkind.com
380|Delek US Holdings|delekus.com
381|FIS|fisglobal.com
382|Accendra Health|accendrahealth.com
383|American Tower|americantower.com
384|NVR|nvrinc.com
385|Interactive Brokers Group|interactivebrokers.com
386|Oshkosh|oshkoshcorp.com
387|Cintas|cintas.com
388|Campbell's|thecampbellscompany.com
389|Vertiv Holdings|vertiv.com
390|Global Payments|globalpayments.com
391|Constellation Brands|cbrands.com
392|AGCO|agcocorp.com
393|Intuitive Surgical|intuitive.com
394|Dana|dana.com
395|Biogen|biogen.com
396|News Corp|newscorp.com
397|Concentrix|concentrix.com
398|WEC Energy Group|wecenergygroup.com
399|VF Corporation|vfc.com
400|Seaboard|seaboardcorp.com
401|Icahn Enterprises|ielp.com
402|Regions Financial|regions.com
403|Thor Industries|thorindustries.com
404|Workday|workday.com
405|Celanese|celanese.com
406|Western Digital|westerndigital.com
407|QVC Group|qvcgrp.com
408|Zoetis|zoetis.com
409|CenterPoint Energy|centerpointenergy.com
410|Equinix|equinix.com
411|Palo Alto Networks|paloaltonetworks.com
412|APA|apacorp.com
413|Old Republic International|oldrepublic.com
414|Comfort Systems USA|comfortsystemsusa.com
415|JetBlue Airways|jetblue.com
416|PPL|pplweb.com
417|Xylem|xylem.com
418|Arista Networks|arista.com
419|Packaging Corp. of America|packagingcorp.com
420|PVH|pvh.com
421|Ovintiv|ovintiv.com
422|Avery Dennison|averydennison.com
423|TransDigm Group|transdigm.com
424|Sprouts Farmers Market|sprouts.com
425|Prologis|prologis.com
426|Franklin Resources|franklinresources.com
427|Eastman Chemical|eastman.com
428|ABM Industries|abm.com
429|NOV|nov.com
430|J.M. Smucker|jmsmucker.com
431|EQT|eqt.com
432|CACI International|caci.com
433|Graphic Packaging|graphicpkg.com
434|Advance Auto Parts|advanceautoparts.com
435|Optimum Communications|optimum.com
436|Sirius XM Holdings|siriusxm.com
437|CMS Energy|cmsenergy.com
438|Hertz Global Holdings|hertz.com
439|Ameren|ameren.com
440|Rockwell Automation|rockwellautomation.com
441|Solventum|solventum.com
442|Monster Beverage|monsterbevcorp.com
443|Nasdaq|nasdaq.com
444|Howmet Aerospace|howmet.com
445|Insight Enterprises|insight.com
446|Zimmer Biomet|zimmerbiomet.com
447|Yum Brands|yum.com
448|Fastenal|fastenal.com
449|Marvell Technology|marvell.com
450|Voya Financial|voya.com
451|American Financial Group|afginc.com
452|Post Holdings|postholdings.com
453|XPO|xpo.com
454|DuPont|dupont.com
455|Sanmina|sanmina.com
456|Taylor Morrison Home|taylormorrison.com
457|Dover|dovercorporation.com
458|Vulcan Materials|vulcanmaterials.com
459|APi Group|apigroupinc.com
460|Roper Technologies|ropertech.com
461|KBR|kbr.com
462|Sonoco Products|sonoco.com
463|Williams-Sonoma|williams-sonomainc.com
464|Commercial Metals|cmc.com
465|Moody's|moodys.com
466|Ingersoll Rand|irco.com
467|Core & Main|coreandmain.com
468|Primoris Services|prim.com
469|Masco|masco.com
470|Somnigroup International|somnigroup.com
471|Resideo Technologies|resideo.com
"""


def load_f500():
    out = []
    for line in F500_RAW.strip().splitlines():
        rank, name, domain = line.split("|")
        out.append({"rank": int(rank), "name": name.strip(), "domain": domain.strip()})
    return out
