"""
Fortune 1000 companies ranked below the Fortune 500 list (ranks 472-954) and their main websites.

Source: us500.com's 2026 Fortune 1000 list (954 public companies published there; the
first 471 are in f500_list.py). Websites were filled in by hand; the bot finds each
company's careers page and job system from the website.
Format: rank|company|website domain
"""

F1000_RAW = """
472|Knight-Swift Transportation|knight-swift.com
473|Par Pacific Holdings|parpacific.com
474|Electronic Arts|ea.com
475|First American Financial|firstam.com
476|Rush Enterprises|rushenterprises.com
477|Ametek|ametek.com
478|RPM International|rpminc.com
479|Sandisk|sandisk.com
480|T. Rowe Price|troweprice.com
481|Genworth Financial|genworth.com
482|Bath & Body Works|bathandbodyworks.com
483|UGI|ugicorp.com
484|Science Applications International (SAIC)|saic.com
485|Watsco|watsco.com
486|Polaris|polaris.com
487|Coca-Cola Consolidated|cokeconsolidated.com
488|Ingredion|ingredion.com
489|Autodesk|autodesk.com
490|Newell Brands|newellbrands.com
491|Coinbase Global|coinbase.com
492|Wynn Resorts|wynnresorts.com
493|Annaly Capital Management|annaly.com
494|Clorox|thecloroxcompany.com
495|Hyatt Hotels|hyatt.com
496|CF Industries Holdings|cfindustries.com
497|Ralph Lauren|ralphlauren.com
498|Rocket Companies|rocketcompanies.com
499|Synopsys|synopsys.com
500|Xerox Holdings|xerox.com
501|Tapestry|tapestry.com
502|Martin Marietta Materials|martinmarietta.com
503|Compass|compass.com
504|PENN Entertainment|pennentertainment.com
505|Agilent Technologies|agilent.com
506|Domtar|domtar.com
507|Weyerhaeuser|weyerhaeuser.com
508|Iron Mountain|ironmountain.com
509|Broadridge Financial Solutions|broadridge.com
510|QXO|qxo.com
511|McCormick|mccormickcorporation.com
512|Insperity|insperity.com
513|Fortinet|fortinet.com
514|Olin|olin.com
515|Brighthouse Financial|brighthousefinancial.com
516|Ares Management|aresmgmt.com
517|Amkor Technology|amkor.com
518|Warner Music Group|wmg.com
519|Jackson Financial|jackson.com
520|Primo Brands|primobrands.com
521|NiSource|nisource.com
522|Hanover Insurance Group|hanover.com
523|NetApp|netapp.com
524|Dillard's|dillards.com
525|Victoria's Secret|victoriassecret.com
526|Avantor|avantorsciences.com
527|ARKO|arkocorp.com
528|Levi Strauss|levistrauss.com
529|CME Group|cmegroup.com
530|Gartner|gartner.com
531|Silgan Holdings|silganholdings.com
532|Lamb Weston Holdings|lambweston.com
533|Crown Castle|crowncastle.com
534|O-I Glass|o-i.com
535|Boise Cascade|bc.com
536|Camping World Holdings|campingworld.com
537|Simon Property Group|simon.com
538|Parsons|parsons.com
539|Stifel Financial|stifel.com
540|Ardent Health|ardenthealth.com
541|UFP Industries|ufpi.com
542|Lyft|lyft.com
543|SS&C Technologies Holdings|ssctech.com
544|KB Home|kbhome.com
545|Organon|organon.com
546|Church & Dwight|churchdwight.com
547|OneMain Holdings|onemainfinancial.com
548|Urban Outfitters|urbn.com
549|Toast|toasttab.com
550|Darling Ingredients|darlingii.com
551|Edwards Lifesciences|edwards.com
552|AppLovin|applovin.com
553|Teledyne Technologies|teledyne.com
554|Host Hotels & Resorts|hosthotels.com
555|Digital Realty Trust|digitalrealty.com
556|Equifax|equifax.com
557|StandardAero|standardaero.com
558|DraftKings|draftkings.com
559|Academy Sports and Outdoors|academy.com
560|Clean Harbors|cleanharbors.com
561|ON Semiconductor (onsemi)|onsemi.com
562|Globe Life|globelifeinsurance.com
563|Mercury General|mercuryinsurance.com
564|Evergy|evergy.com
565|Petco Health and Wellness|petco.com
566|Encompass Health|encompasshealth.com
567|Regal Rexnord|regalrexnord.com
568|Agilon Health|agilonhealth.com
569|Snap|snap.com
570|Brown & Brown|bbrown.com
571|Coty|coty.com
572|Texas Roadhouse|texasroadhouse.com
573|Meritage Homes|meritagehomes.com
574|Hubbell|hubbell.com
575|Dauch (American Axle)|aam.com
576|Ventas|ventasreit.com
577|U-Haul Holding|uhaul.com
578|Coherent|coherent.com
579|Chemours|chemours.com
580|Vistance Networks (CommScope)|commscope.com
581|Realty Income|realtyincome.com
582|RXO|rxo.com
583|NGL Energy Partners|nglenergypartners.com
584|Huntsman|huntsman.com
585|Schneider National|schneider.com
586|Option Care Health|optioncarehealth.com
587|Take-Two Interactive Software|take2games.com
588|Paychex|paychex.com
589|American Eagle Outfitters|aeo-inc.com
590|Dycom Industries|dycomind.com
591|Tutor Perini|tutorperini.com
592|Veralto|veralto.com
593|Old Dominion Freight Line|odfl.com
594|EPAM Systems|epam.com
595|Tetra Tech|tetratech.com
596|Maximus|maximus.com
597|Terex|terex.com
598|Puget Energy|pse.com
599|Cornerstone Building Brands|cornerstonebuildingbrands.com
600|Zebra Technologies|zebra.com
601|Rivian Automotive|rivian.com
602|Brinker International|brinker.com
603|Robert Half|roberthalf.com
604|Keysight Technologies|keysight.com
605|Western Alliance Bancorp|westernalliancebancorporation.com
606|Brunswick|brunswick.com
607|Lineage|onelineage.com
608|Mattel|mattel.com
609|Pinnacle West Capital|pinnaclewest.com
610|Selective Insurance Group|selective.com
611|Ingles Markets|ingles-markets.com
612|Cadence Design Systems|cadence.com
613|Greif|greif.com
614|Pool|poolcorp.com
615|PACS Group|pacs.com
616|Antero Resources|anteroresources.com
617|PriceSmart|pricesmart.com
618|Abercrombie & Fitch|abercrombie.com
619|Brink's|brinks.com
620|Flowers Foods|flowersfoods.com
621|First Solar|firstsolar.com
622|Atlassian|atlassian.com
623|Lennox International|lennox.com
624|Under Armour|underarmour.com
625|Snap-on|snapon.com
626|ResMed|resmed.com
627|Albemarle|albemarle.com
628|Incyte|incyte.com
629|American Water Works|amwater.com
630|CoreWeave|coreweave.com
631|ADT|adt.com
632|Twilio|twilio.com
633|Permian Resources|permianres.com
634|Ensign Group|ensigngroup.net
635|Hilton Grand Vacations|hgv.com
636|Marriott Vacations Worldwide|marriottvacationsworldwide.com
637|Carlisle|carlisle.com
638|TriNet Group|trinet.com
639|Deckers Outdoor|deckers.com
640|First Horizon|firsthorizon.com
641|Weis Markets|weismarkets.com
642|GoDaddy|godaddy.com
643|Nexstar Media Group|nexstar.tv
644|Zions Bancorp|zionsbancorporation.com
645|Domino's Pizza|dominos.com
646|Graham Holdings|grahamholdings.com
647|Roblox|roblox.com
648|Chord Energy|chordenergy.com
649|Zoom Communications|zoom.com
650|AMC Entertainment Holdings|amctheatres.com
651|TelevisaUnivision|televisaunivision.com
652|Patterson-UTI Energy|patenergy.com
653|Public Storage|publicstorage.com
654|CrowdStrike Holdings|crowdstrike.com
655|Flagstar Bank|flagstar.com
656|Rithm Capital|rithmcap.com
657|Kemper|kemper.com
658|Carlyle Group|carlyle.com
659|AGNT (Anywhere Real Estate)|anywhere.re
660|SoFi Technologies|sofi.com
661|Ciena|ciena.com
662|Five Below|fivebelow.com
663|Landstar System|landstar.com
664|Qnity Electronics|qnityelectronics.com
665|Roku|roku.com
666|Flowserve|flowserve.com
667|Elanco Animal Health|elanco.com
668|Cboe Global Markets|cboe.com
669|SiteOne Landscape Supply|siteone.com
670|Atmos Energy|atmosenergy.com
671|Hasbro|hasbro.com
672|Bread Financial Holdings|breadfinancial.com
673|Upbound Group|upbound.com
674|Grocery Outlet Holding|groceryoutlet.com
675|Floor & Decor Holdings|flooranddecor.com
676|Snowflake|snowflake.com
677|East West Bancorp|eastwestbank.com
678|TPG|tpg.com
679|DexCom|dexcom.com
680|Copart|copart.com
681|AGNC Investment|agnc.com
682|ATI|atimaterials.com
683|Timken|timken.com
684|TransUnion|transunion.com
685|Ryerson Holding|ryerson.com
686|Applied Industrial Technologies|applied.com
687|Corpay|corpay.com
688|Viasat|viasat.com
689|Toro|thetorocompany.com
690|CNO Financial Group|cnoinc.com
691|HEICO|heico.com
692|V2X|gov2x.com
693|Palantir Technologies|palantir.com
694|Harley-Davidson|harley-davidson.com
695|Robinhood Markets|robinhood.com
696|Fortune Brands Innovations|fbin.com
697|Popular|popular.com
698|Granite Construction|graniteconstruction.com
699|Webster Financial|websterbank.com
700|M/I Homes|mihomes.com
701|Microchip Technology|microchip.com
702|EquipmentShare|equipmentshare.com
703|Herc Holdings|hercrentals.com
704|Opendoor Technologies|opendoor.com
705|Alliant Energy|alliantenergy.com
706|NCR Atleos|ncratleos.com
707|Acuity|acuitybrands.com
708|Illumina|illumina.com
709|Dream Finders Homes|dreamfindershomes.com
710|Service Corp. International|sci-corp.com
711|IDEXX Laboratories|idexx.com
712|PennyMac Financial Services|pennymac.com
713|Cal-Maine Foods|calmainefoods.com
714|Kelly Services|kellyservices.com
715|Euronet Worldwide|euronetworldwide.com
716|Lincoln Electric Holdings|lincolnelectric.com
717|Wintrust Financial|wintrust.com
718|Pinterest|pinterest.com
719|Generac Holdings|generac.com
720|Akamai Technologies|akamai.com
721|Shift4 Payments|shift4.com
722|Mueller Industries|muellerindustries.com
723|Core Natural Resources|corenaturalresources.com
724|Fortive|fortive.com
725|Chefs' Warehouse|chefswarehouse.com
726|UMB Financial|umb.com
727|Calumet|calumet.com
728|LCI Industries|lci1.com
729|Century Communities|centurycommunities.com
730|Valmont Industries|valmont.com
731|Hologic|hologic.com
732|Cooper Cos.|coopercos.com
733|Boyd Gaming|boydgaming.com
734|Skyworks Solutions|skyworksinc.com
735|SkyWest|skywest.com
736|Leggett & Platt|leggett.com
737|Western Union|westernunion.com
738|Crocs|crocs.com
739|Align Technology|aligntech.com
740|Plexus|plexus.com
741|Mettler-Toledo International|mt.com
742|Travel + Leisure|travelandleisureco.com
743|Charles River Laboratories|criver.com
744|ArcBest|arcb.com
745|Liberty Energy|libertyenergy.com
746|VICI Properties|viciproperties.com
747|Everforth|everforth.com
748|Brown-Forman|brown-forman.com
749|Bloomin' Brands|bloominbrands.com
750|Patrick Industries|patrickind.com
751|Alignment Healthcare|alignmenthealth.com
752|Callaway Golf|callawaygolf.com
753|ITT|itt.com
754|Gen Digital|gendigital.com
755|Middleby|middleby.com
756|MKS|mks.com
757|Evercore|evercore.com
758|iHeartMedia|iheartmedia.com
759|Peabody Energy|peabodyenergy.com
760|Moog|moog.com
761|Western Midstream Partners|westernmidstream.com
762|A.O. Smith|aosmith.com
763|Diebold Nixdorf|dieboldnixdorf.com
764|JBT Marel|jbtmarel.com
765|FTI Consulting|fticonsulting.com
766|AptarGroup|aptar.com
767|MSC Industrial Direct|mscdirect.com
768|Hyster-Yale|hyster-yale.com
769|Visteon|visteon.com
770|Rollins|rollins.com
771|H&R Block|hrblock.com
772|SouthState Bank|southstatebank.com
773|Cheesecake Factory|thecheesecakefactory.com
774|Everus Construction Group|everus.com
775|Helmerich & Payne|helmerichpayne.com
776|Instacart|instacart.com
777|Old National Bancorp|oldnational.com
778|Hub Group|hubgroup.com
779|Frontier Group Holdings|flyfrontier.com
780|Qorvo|qorvo.com
781|Alnylam Pharmaceuticals|alnylam.com
782|Cabot|cabotcorp.com
783|Sally Beauty Holdings|sallybeautyholdings.com
784|Matador Resources|matadorresources.com
785|Donaldson|donaldson.com
786|Dentsply Sirona|dentsplysirona.com
787|MillerKnoll|millerknoll.com
788|California Resources|crc.com
789|Everpure (Pure Storage)|purestorage.com
790|FirstCash Holdings|firstcash.com
791|MYR Group|myrgroup.com
792|Virtu Financial|virtu.com
793|GameStop|gamestop.com
794|EnerSys|enersys.com
795|Trimble|trimble.com
796|Garrett Motion|garrettmotion.com
797|Crescent Energy|crescentenergyco.com
798|Portland General Electric|portlandgeneral.com
799|Woodward|woodward.com
800|Advantage Solutions|advantagesolutions.net
801|Extra Space Storage|extraspace.com
802|Curtiss-Wright|curtisswright.com
803|Valley National Bancorp|valley.com
804|Match Group|mtch.com
805|Cracker Barrel Old Country Store|crackerbarrel.com
806|Phinia|phinia.com
807|BXP|bxp.com
808|H.B. Fuller|hbfuller.com
809|FMC|fmc.com
810|IDEX|idexcorp.com
811|RH|rh.com
812|Bruker|bruker.com
813|Datadog|datadoghq.com
814|Scotts Miracle-Gro|scottsmiraclegro.com
815|Columbia Sportswear|columbiasportswearcompany.com
816|BOK Financial|bokf.com
817|Kaiser Aluminum|kaiseraluminum.com
818|IES Holdings|ies-co.com
819|Kirby|kirbycorp.com
820|First National of Nebraska|fnni.com
821|Sylvamo|sylvamo.com
822|Primerica|primerica.com
823|CrossAmerica Partners|crossamericapartners.com
824|Matson|matson.com
825|Madison Air Solutions|madisonair.com
826|Light & Wonder|lnw.com
827|Acadia Healthcare|acadiahealthcare.com
828|Surgery Partners|surgerypartners.com
829|Pinnacle Financial Partners|pnfp.com
830|Teleflex|teleflex.com
831|Newmark Group|nmrk.com
832|Telephone & Data Systems|tdsinc.com
833|Avient|avient.com
834|OGE Energy|ogeenergy.com
835|CoStar Group|costargroup.com
836|Exact Sciences|exactsciences.com
837|AdaptHealth|adapthealth.com
838|Greenbrier|gbrx.com
839|Saia|saia.com
840|Affirm Holdings|affirm.com
841|BioMarin Pharmaceutical|biomarin.com
842|DocuSign|docusign.com
843|Columbia Banking System|columbiabankingsystem.com
844|JELD-WEN Holding|jeld-wen.com
845|Magnera|magnera.com
846|Navient|navient.com
847|BWX Technologies|bwxt.com
848|Entegris|entegris.com
849|Veeva Systems|veeva.com
850|Brookdale Senior Living|brookdale.com
851|Teradyne|teradyne.com
852|Lazard|lazard.com
853|United Therapeutics|unither.com
854|Astrana Health|astranahealth.com
855|Sinclair|sbgi.net
856|Waters|waters.com
857|SM Energy|sm-energy.com
858|Kontoor Brands|kontoorbrands.com
859|Knife River|kniferiver.com
860|MSCI|msci.com
861|HubSpot|hubspot.com
862|Central Garden & Pet|central.com
863|Range Resources|rangeresources.com
864|Cinemark Holdings|cinemark.com
865|SLM (Sallie Mae)|salliemae.com
866|Six Flags Entertainment|sixflags.com
867|Gray Media|gray.tv
868|Equity Residential|equityapartments.com
869|Worthington Steel|worthingtonsteel.com
870|F5|f5.com
871|Hawaiian Electric Industries|hei.com
872|Vontier|vontier.com
873|West Pharmaceutical Services|westpharma.com
874|Verisk Analytics|verisk.com
875|Vishay Intertechnology|vishay.com
876|UL Solutions|ul.com
877|Ryan Specialty Holdings|ryansg.com
878|Conduent|conduent.com
879|ScanSource|scansource.com
880|AvalonBay Communities|avaloncommunities.com
881|Amneal Pharmaceuticals|amneal.com
882|Sumisho Air Lease|airleasecorp.com
883|Allison Transmission Holdings|allisontransmission.com
884|Life Time Group Holdings|lifetime.life
885|Centuri Holdings|centuri.com
886|Hovnanian Enterprises|khov.com
887|Werner Enterprises|werner.com
888|Installed Building Products|installedbuildingproducts.com
889|Alexandria Real Estate Equities|are.com
890|Vail Resorts|vailresorts.com
891|Nextpower|nextpower.com
892|G-III Apparel Group|giii.com
893|Sunrun|sunrun.com
894|BlueLinx Holdings|bluelinxco.com
895|Energizer Holdings|energizerholdings.com
896|Universal|universalcorp.com
897|Sabre|sabre.com
898|BGC Group|bgcg.com
899|Globus Medical|globusmedical.com
900|Bright Horizons Family Solutions|brighthorizons.com
901|Churchill Downs|churchilldownsincorporated.com
902|Stewart Information Services|stewart.com
903|Cullen/Frost Bankers|frostbank.com
904|Okta|okta.com
905|Stagwell|stagwellglobal.com
906|TTM Technologies|ttm.com
907|Advanced Drainage Systems|adspipe.com
908|Carter's|carters.com
909|Trade Desk|thetradedesk.com
910|Designer Brands|designerbrands.com
911|Etsy|etsy.com
912|Arcosa|arcosa.com
913|Carpenter Technology|carpentertechnology.com
914|PC Connection|connection.com
915|Blue Owl Capital|blueowl.com
916|Neurocrine Biosciences|neurocrine.com
917|Revvity|revvity.com
918|Atkore|atkore.com
919|ESAB|esab.com
920|HNI|hnicorp.com
921|New York Times|nytco.com
922|Healthpeak Properties|healthpeak.com
923|DNOW|dnow.com
924|SBA Communications|sbasite.com
925|Construction Partners|constructionpartners.net
926|Spectrum Brands Holdings|spectrumbrands.com
927|Bank OZK|ozk.com
928|Winnebago Industries|winnebagoind.com
929|Nordson|nordson.com
930|Monolithic Power Systems|monolithicpower.com
931|Oceaneering International|oceaneering.com
932|AAR|aarcorp.com
933|Axon Enterprise|axon.com
934|Korn Ferry|kornferry.com
935|CBIZ|cbiz.com
936|Caleres|caleres.com
937|Playtika Holding|playtika.com
938|Circle Internet Group|circle.com
939|Cooper-Standard Holdings|cooperstandard.com
940|PTC|ptc.com
941|Vestis|vestis.com
942|MasterBrand|masterbrand.com
943|KinderCare Learning|kindercare.com
944|AMN Healthcare Services|amnhealthcare.com
945|QuidelOrtho|quidelortho.com
946|Invitation Homes|invitationhomes.com
947|NewMarket|newmarket.com
948|Fortrea Holdings|fortrea.com
949|Envista Holdings|envistaco.com
950|Murphy Oil|murphyoilcorp.com
951|Global Business Travel Group (Amex GBT)|amexglobalbusinesstravel.com
952|Belden|belden.com
953|Insulet|insulet.com
954|Louisiana-Pacific|lpcorp.com
"""


def load_f1000_rest():
    out = []
    for line in F1000_RAW.strip().splitlines():
        if not line.strip():
            continue
        rank, name, domain = line.split("|")
        out.append({"rank": int(rank), "name": name.strip(), "domain": domain.strip(), "list": "Fortune 1000"})
    return out
