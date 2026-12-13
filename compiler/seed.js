"use strict";
let p_anka_mala = [ "0123456789" , "०१२३४५६७८९" , "০১২৩৪৫৬৭৮৯" , "੦੧੨੩੪੫੬੭੮੯" , "૦૧૨૩૪૫૬૭૮૯" , "୦୧୨୩୪୫୬୭୮୯" , "௦௧௨௩௪௫௬௭௮௯" , "౦౧౨౩౪౫౬౭౮౯" , "೦೧೨೩೪೫೬೭೮೯" , "൦൧൨൩൪൫൬൭൮൯" ] ; 
 function p_anka ( p_varna ) { 
 if ( p_varna >= 48 && p_varna <= 57 ) { 
 return p_varna - 48 ; 
 } 
 if ( p_varna >= 2406 && p_varna <= 3439 ) { 
 let p_antara = ( p_varna - 2406 ) % 128 ; 
 if ( p_antara <= 9 ) { 
 return p_antara ; 
 } 
 } 
 return -1 ; 
 } 
 function p_virati ( p_varna ) { 
 return p_varna === 32 || ( p_varna >= 9 && p_varna <= 13 ) || p_varna === 133 || p_varna === 160 || p_varna === 5760 || ( p_varna >= 8192 && p_varna <= 8202 ) || p_varna === 8232 || p_varna === 8233 || p_varna === 8239 || p_varna === 8287 || p_varna === 12288 ; 
 } 
 let p_akshara_niyama = new RegExp ( "^[\\p{Alphabetic}]$" , "u" ) ; 
 let p_anga_niyama = new RegExp ( "^[\\p{Alphabetic}\\p{Mark}\\p{Number}]$" , "u" ) ; 
 let p_varga_kosha = [ ] ; 
 function p_varga ( p_varna ) { 
 let p_krama = p_varna - 2304 ; 
 let p_jati = p_varga_kosha [ p_krama ] ; 
 if ( p_jati ) { 
 return p_jati ; 
 } 
 let p_rupa = String . fromCodePoint ( p_varna ) ; 
 if ( p_akshara_niyama . test ( p_rupa ) ) { 
 p_jati = 3 ; 
 } 
 else if ( p_anga_niyama . test ( p_rupa ) ) { 
 p_jati = 2 ; 
 } 
 else { 
 p_jati = 1 ; 
 } 
 p_varga_kosha [ p_krama ] = p_jati ; 
 return p_jati ; 
 } 
 function p_akshara ( p_varna ) { 
 if ( p_varna < 128 ) { 
 return ( p_varna >= 97 && p_varna <= 122 ) || ( p_varna >= 65 && p_varna <= 90 ) || p_varna === 95 ; 
 } 
 if ( p_varna >= 2304 && p_varna < 3584 ) { 
 return p_varga ( p_varna ) === 3 ; 
 } 
 return p_varna >= 128 && p_akshara_niyama . test ( String . fromCodePoint ( p_varna ) ) ; 
 } 
 function p_padanga ( p_varna ) { 
 if ( p_varna < 128 ) { 
 return p_akshara ( p_varna ) || ( p_varna >= 48 && p_varna <= 57 ) ; 
 } 
 if ( p_varna >= 2304 && p_varna < 3584 ) { 
 return p_varga ( p_varna ) >= 2 ; 
 } 
 if ( p_varna === 8204 || p_varna === 8205 ) { 
 return true ; 
 } 
 return p_varna >= 128 && p_anga_niyama . test ( String . fromCodePoint ( p_varna ) ) ; 
 } 
 function p_dosha ( p_sthiti , p_sandesha ) { 
 throw new Error ( p_sthiti . p_pankti + ":" + p_sthiti . p_stambha + ": " + p_sandesha ) ; 
 } 
 function p_arambha ( p_patha ) { 
 let p_adi = 0 ; 
 if ( p_patha [ 0 ] === "\uFEFF" ) { 
 p_adi = 1 ; 
 } 
 return { 
 p_patha : p_patha , p_adi : p_adi , p_anta : p_adi , p_pankti : 1 , p_moola : p_adi , p_stambha : 1 , p_yugma : 0 , p_pada : "" , p_jati : "" , p_sarala : true } 
 ; 
 } 
 function p_agrima ( p_sthiti , p_mula ) { 
 let p_patha = p_sthiti . p_patha ; 
 let p_sima = p_patha . length ; 
 let p_i = p_sthiti . p_anta ; 
 while ( p_i < p_sima ) { 
 let p_v = p_patha . codePointAt ( p_i ) ; 
 if ( p_v === 35 ) { 
 while ( p_i < p_sima && p_patha [ p_i ] !== "\n" && p_patha [ p_i ] !== "\r" && p_patha [ p_i ] !== "\u2028" && p_patha [ p_i ] !== "\u2029" ) { 
 p_i = p_i + 1 ; 
 } 
 continue ; 
 } 
 if ( ! p_virati ( p_v ) ) { 
 break ; 
 } 
 p_i = p_i + 1 ; 
 if ( p_v === 10 || p_v === 13 || p_v === 8232 || p_v === 8233 ) { 
 if ( p_v === 13 && p_patha [ p_i ] === "\n" ) { 
 p_i = p_i + 1 ; 
 } 
 p_sthiti . p_pankti = p_sthiti . p_pankti + 1 ; 
 p_sthiti . p_moola = p_i ; 
 p_sthiti . p_yugma = 0 ; 
 } 
 } 
 p_sthiti . p_adi = p_i ; 
 p_sthiti . p_stambha = p_i - p_sthiti . p_moola - p_sthiti . p_yugma + 1 ; 
 if ( p_i === p_sima ) { 
 p_sthiti . p_pada = "" ; 
 p_sthiti . p_jati = "anta" ; 
 p_sthiti . p_anta = p_i ; 
 return ; 
 } 
 let p_varna = p_patha . codePointAt ( p_i ) ; 
 let p_jati = "chihna" ; 
 if ( p_akshara ( p_varna ) ) { 
 p_jati = "shabda" ; 
 p_sthiti . p_sarala = p_varna < 128 ; 
 if ( p_varna > 65535 ) { 
 p_i = p_i + 1 ; 
 p_sthiti . p_yugma = p_sthiti . p_yugma + 1 ; 
 } 
 p_i = p_i + 1 ; 
 while ( p_i < p_sima ) { 
 let p_v = p_patha . codePointAt ( p_i ) ; 
 if ( ! p_padanga ( p_v ) ) { 
 break ; 
 } 
 if ( p_v >= 128 ) { 
 p_sthiti . p_sarala = false ; 
 } 
 if ( p_v > 65535 ) { 
 p_i = p_i + 1 ; 
 p_sthiti . p_yugma = p_sthiti . p_yugma + 1 ; 
 } 
 p_i = p_i + 1 ; 
 } 
 } 
 else if ( p_mula && p_varna === 48 && p_patha [ p_i + 1 ] === "x" ) { 
 p_jati = "shodasha" ; 
 p_i = p_i + 2 ; 
 while ( p_i < p_sima && "0123456789abcdefABCDEF" . indexOf ( p_patha [ p_i ] ) >= 0 ) { 
 p_i = p_i + 1 ; 
 } 
 if ( p_i === p_sthiti . p_adi + 2 ) { 
 p_dosha ( p_sthiti , "expected hexadecimal digits" ) ; 
 } 
 } 
 else if ( p_anka ( p_varna ) >= 0 || ( p_varna === 45 && p_anka ( p_patha . codePointAt ( p_i + 1 ) ) >= 0 ) ) { 
 p_jati = "sankhya" ; 
 p_i = p_i + 1 ; 
 while ( p_i < p_sima && p_anka ( p_patha . codePointAt ( p_i ) ) >= 0 ) { 
 p_i = p_i + 1 ; 
 } 
 } 
 else if ( p_mula && p_varna === 34 ) { 
 p_jati = "mala" ; 
 p_i = p_i + 1 ; 
 while ( p_i < p_sima && p_patha [ p_i ] !== "\"" && p_patha [ p_i ] !== "\n" && p_patha [ p_i ] !== "\r" ) { 
 if ( p_patha [ p_i ] === "\\" ) { 
 p_i = p_i + 1 ; 
 } 
 if ( p_patha . codePointAt ( p_i ) > 65535 ) { 
 p_i = p_i + 1 ; 
 p_sthiti . p_yugma = p_sthiti . p_yugma + 1 ; 
 } 
 p_i = p_i + 1 ; 
 } 
 if ( p_patha [ p_i ] !== "\"" ) { 
 p_dosha ( p_sthiti , "unterminated string" ) ; 
 } 
 p_i = p_i + 1 ; 
 } 
 else { 
 if ( p_varna > 65535 ) { 
 p_i = p_i + 1 ; 
 p_sthiti . p_yugma = p_sthiti . p_yugma + 1 ; 
 } 
 p_i = p_i + 1 ; 
 if ( p_mula ) { 
 let p_dvaya = p_patha . slice ( p_i - 1 , p_i + 1 ) ; 
 if ( p_dvaya === "==" || p_dvaya === "!=" || p_dvaya === "<=" || p_dvaya === ">=" || p_dvaya === "&&" || p_dvaya === "||" ) { 
 p_i = p_i + 1 ; 
 } 
 } 
 } 
 p_sthiti . p_anta = p_i ; 
 p_sthiti . p_jati = p_jati ; 
 p_sthiti . p_pada = p_patha . slice ( p_sthiti . p_adi , p_i ) ; 
 } 
 function p_purna ( p_sthiti ) { 
 let p_pada = p_sthiti . p_pada ; 
 let p_rina = p_pada [ 0 ] === "-" ; 
 let p_i = 0 ; 
 let p_sima = "9223372036854775807" ; 
 if ( p_rina ) { 
 p_i = 1 ; 
 p_sima = "9223372036854775808" ; 
 } 
 while ( p_i < p_pada . length && p_anka ( p_pada . codePointAt ( p_i ) ) === 0 ) { 
 p_i = p_i + 1 ; 
 } 
 if ( p_i === p_pada . length ) { 
 return "0" ; 
 } 
 if ( p_pada . length - p_i > 19 ) { 
 p_dosha ( p_sthiti , "integer is outside the signed 64-bit range" ) ; 
 } 
 let p_ankah = "" ; 
 while ( p_i < p_pada . length ) { 
 p_ankah = p_ankah + p_anka ( p_pada . codePointAt ( p_i ) ) ; 
 p_i = p_i + 1 ; 
 } 
 if ( p_ankah . length === 19 && p_ankah > p_sima ) { 
 p_dosha ( p_sthiti , "integer is outside the signed 64-bit range" ) ; 
 } 
 if ( p_rina ) { 
 return "-" + p_ankah ; 
 } 
 return p_ankah ; 
 } 
 let p_mula_shabdah = new Map ( [ [ "karya" , "function" ] , [ "nirdhara" , "let" ] , [ "yadi" , "if" ] , [ "anyatha" , "else" ] , [ "yavat" , "while" ] , [ "phala" , "return" ] , [ "virama" , "break" ] , [ "agre" , "continue" ] , [ "satya" , "true" ] , [ "asatya" , "false" ] , [ "shunya" , "null" ] , [ "navam" , "new" ] , [ "kshipa" , "throw" ] , [ "truti" , "Error" ] , [ "kosha" , "Map" ] , [ "niyama" , "RegExp" ] , [ "pariksha" , "test" ] , [ "mala" , "String" ] , [ "mahanka" , "BigInt" ] , [ "laghuka" , "Number" ] , [ "sanketa" , "codePointAt" ] , [ "varnat" , "fromCodePoint" ] , [ "samana" , "normalize" ] , [ "dairghya" , "length" ] , [ "khanda" , "slice" ] , [ "yojana" , "join" ] , [ "punah" , "repeat" ] , [ "sandhaya" , "push" ] , [ "apanaya" , "pop" ] , [ "labha" , "get" ] , [ "dhara" , "set" ] , [ "asti" , "has" ] , [ "anvesha" , "indexOf" ] , [ "mula_sankalana" , "p_compile_core" ] , [ "sankalana" , "p_compile" ] ] ) ; 
 function p_compile_core ( p_patha ) { 
 let p_sthiti = p_arambha ( p_patha ) ; 
 let p_lekhah = [ ] ; 
 p_agrima ( p_sthiti , true ) ; 
 while ( p_sthiti . p_jati !== "anta" ) { 
 let p_pada = p_sthiti . p_pada ; 
 if ( p_sthiti . p_jati === "shabda" ) { 
 let p_artha = p_mula_shabdah . get ( p_pada ) ; 
 if ( p_artha ) { 
 p_pada = p_artha ; 
 } 
 else { 
 p_pada = "p_" + p_pada ; 
 } 
 } 
 else if ( p_sthiti . p_jati === "sankhya" ) { 
 p_pada = p_purna ( p_sthiti ) ; 
 } 
 else if ( p_sthiti . p_jati === "chihna" ) { 
 if ( p_pada === "==" || p_pada === "!=" ) { 
 p_pada = p_pada + "=" ; 
 } 
 else if ( p_pada !== "&&" && p_pada !== "||" && p_pada !== "<=" && p_pada !== ">=" && "()[]{}.,:;+-*/%<>=!" . indexOf ( p_pada ) < 0 ) { 
 p_dosha ( p_sthiti , "unexpected core symbol '" + p_pada + "'" ) ; 
 } 
 } 
 p_lekhah . push ( p_pada ) ; 
 if ( p_pada === ";" || p_pada === "{" || p_pada === "}" ) { 
 p_lekhah . push ( "\n" ) ; 
 } 
 p_agrima ( p_sthiti , true ) ; 
 } 
 return "\"use strict\";\n" + p_lekhah . join ( " " ) + "\n" ; 
 } 

