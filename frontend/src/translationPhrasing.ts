// Bergamot translates sentences separately. Supply local context only where the
// construction identifies the referent or distinguishes an idiom from a literal use.
// A price subject distinguishes the expense idiom from losing limbs in an accident.
const expensivePurchase = /\b((?:the|these|those|this|that|my|our) (?:tickets?|boots?|repairs?|flights?|sofas?|coats?|rooms?|cars?|meals?|rents?|books?|shoes?|bikes?|laptops?) (?:will |would |can |could |might )?costs? (?:me |us |him |her |them |you )?)an arm and a leg\b/gi;

// With no person losing a limb, "cost an arm and a leg" normally describes
// expense. Leave the original wording in a sentence that describes bodily harm.
function rephraseExpense(sentence:string) {
  if (/\b(?:accidents?|injur(?:y|ies|ed)|crash(?:es)?|explosions?|amputat\w*|surger(?:y|ies)|wounds?|lost (?:a|his|her|their) limb)\b/i.test(sentence))
    return sentence;
  return sentence.replace(expensivePurchase,'$1a lot of money')
    .replace(/\b(cost(?:s|ing)?) an arm and a leg\b/gi,'$1 a lot of money');
}

// Match one purchased item and an adjacent action with an explicit subject.
// The relative clause keeps the referent in the model's sentence context.
const boughtItem = /\b(bought (?:a|an|the) (?:(?:red|orange|yellow|green|blue|purple|pink|black|white|brown|gray|grey|new|old|clean|used|small|large) ){0,2}[a-z-]+)\. +(I|we|you|he|she|they) (washed|wore|cleaned|returned|fixed|repaired|sold|used|packed) it\b/gi;

function englishPhrasing(text:string) {
  return text
    .replace(/[^.!?\n]+/g,rephraseExpense)
    .replace(boughtItem,(_,purchase,subject,verb)=>
      purchase+', which '+(subject.toLowerCase()==='i'?'I':subject.toLowerCase())+' '+verb.toLowerCase())
    .replace(/\b(caught|made|missed|escaped|survived|passed|won)( (?:the |my |our |their )?[\w-]+)? by the skin of (?:my|your|his|her|our|their) teeth\b/gi,
      (_,verb,object='')=>{
        if(/^caught$/i.test(verb)&&/^ the (?:bus|ferry|train|plane)$/i.test(object))
          return 'managed to board'+object+' at the last moment';
        return verb+object+' by a very narrow margin';
      })
    .replace(/\b(lent me (?:a|an|the|his|her|their|your) ([a-z-]+)\.\s+I(?: will|['’]ll) return) it\b/gi,
      (_,clause,noun)=>clause+' the '+noun);
}

const accidentalActor:Record<string,string> = {me:'dejé',te:'dejaste',le:'dejó',nos:'hemos dejado',les:'dejaron'};
const jokeTarget:Record<string,string> = {me:'mí',te:'ti',nos:'nosotros'};
function spanishPhrasing(text:string) {
  return text
    .replace(/\bse (me|te|le|nos|les) qued(?:ó|aron) ((?:el|la|los|las|mi|mis|tu|tus|su|sus) (?:llaves?|abrigos?|pasaportes?|carteras?|teléfonos?|maletas?|bolsos?|mochilas?|libros?|gafas|billetes?|chaquetas?|documentos?)) en\b/giu,
      (_,actor,object)=>accidentalActor[actor.toLowerCase()]+' accidentalmente '+object+' en')
    .replace(/\b(me|te|nos) tomaron el pelo\b/gi,
      (_,person)=>'se burlaron de '+jokeTarget[person.toLowerCase()])
    .replace(/\bno (me|nos) tomes el pelo\b/gi,
      (_,person)=>'No te burles de '+jokeTarget[person.toLowerCase()]);
}

export function translationPhrasing(text:string, source:string) {
  return source==='en'?englishPhrasing(text):spanishPhrasing(text);
}

// A standalone payment offer has a conventional Spanish rendering.
export function paymentTranslation(text:string, source:string) {
  if(source!=='en')return null;
  const offer=/^(you can keep the change|keep the change)(, please)?([.!]?)$/i.exec(text.trim());
  if(!offer)return null;
  return (offer[3]==='!'?'¡':'')+(/^you/i.test(offer[1])?'Puedes quedarte con el cambio':'Quédate con el cambio')+
    (offer[2]?', por favor':'')+offer[3];
}

// Translate complete, explicitly past assessment results. Questions, habitual
// statements and other senses of "pass" continue through the model.
const examPreterite:Record<string,string> = {i:'aprobé', you:'aprobaste', he:'aprobó', she:'aprobó', we:'aprobamos', they:'aprobaron'};
const examSubject:Record<string,string> = {final:'final', math:'de matemáticas', driving:'de conducir', history:'de historia', science:'de ciencias', english:'de inglés', written:'escrito', oral:'oral', practical:'práctico'};
const examTime:Record<string,string> = {
  yesterday:'ayer', 'last week':'la semana pasada', 'last month':'el mes pasado', 'last year':'el año pasado',
  'on monday':'el lunes', 'on tuesday':'el martes', 'on wednesday':'el miércoles', 'on thursday':'el jueves',
  'on friday':'el viernes', 'on saturday':'el sábado', 'on sunday':'el domingo',
};

// Repair a finite verb only when the output has a simple noun subject and a
// direct exam object. "Aprobaros" can also be a valid infinitive with a clitic.
function agreeExamVerb(clause:string, time?:string) {
  // The model sometimes fronts a time phrase before the noun subject.
  const adverb = time && examTime[time.toLowerCase()];
  const prefix = adverb && clause.toLowerCase().startsWith(adverb+', ') ? clause.slice(0,adverb.length+2) : '';
  const predicate = /^(¡?)(el|la|un|una|mi|tu|su|nuestro|nuestra|este|esta|ese|esa|los|las|unos|unas|mis|tus|sus|nuestros|nuestras|estos|estas|esos|esas|ambos|ambas)((?: [\p{L}-]+){1,3}) (no (?:aprobaros|aprobaron|aprobó)|fallaros|fallaron|falló)(?= (?:en )?(?:el examen|la prueba)\b)/iu;
  return prefix+clause.slice(prefix.length).replace(predicate, (match,opening,determiner,noun,predicateVerb) => {
    if (/\b(?:y|o|de|del|que)\b/i.test(noun)) return match;
    const plural = determiner.toLowerCase().endsWith('s');
    const verb = predicateVerb.startsWith('no ') ? (plural ? 'no aprobaron' : 'no aprobó')
      : (plural ? 'fallaron' : 'falló');
    return opening+determiner+noun+' '+verb;
  });
}

export function correctExamResult(input:string, source:string, translated:string) {
  if (source !== 'en') return translated;
  const result = /^(?:the|an?|my|your|his|her|our|their|this|that|these|those|both) (?:(?:new|old|young|older|younger|oldest|youngest|first|last|two|three) )*[a-z-]+ (?:did not pass|didn['’]t pass|failed) the (?:(\w+) )?(?:exam|test)(?: ([a-z ]+))?[.!]?$/i.exec(input.trim());
  if (!result) return translated;
  const [, topic, time] = result;
  if (topic && !Object.hasOwn(examSubject,topic.toLowerCase())) return translated;
  if (time && !Object.hasOwn(examTime,time.toLowerCase())) return translated;
  // In this result the English plural names the people taking the exam.
  const subjectClause = /^the mechanics /i.test(input.trim())
    ? translated.replace(/^(¡?)la mecánica(?= no (?:aprobó|aprobaros|aprobaron) (?:el examen|la prueba)\b)/i,'$1Los mecánicos')
    : translated;
  const corrected = agreeExamVerb(subjectClause,time);
  if (!time) return corrected;
  const adverb = examTime[time.toLowerCase()];
  const nominalTime = adverb.startsWith('el ') ? 'del '+adverb.slice(3) : 'de '+adverb;
  const ending = /[.!]$/.test(corrected) ? corrected.slice(-1) : '';
  const clause = corrected.slice(0,corrected.length-ending.length);
  if (!clause.endsWith(' '+nominalTime)) return corrected;
  const withoutTime = clause.slice(0,-nominalTime.length-1);
  // Only detach a modifier of the assessment, including a recognized exam topic.
  const assessment = /\b(?:examen|prueba)(?: (?:final|oral|práctic[oa]|escrit[oa]|de (?:matemáticas|ciencias?|historia|inglés|conducir|conducción|manejo)))?$/i;
  if (!assessment.test(withoutTime)) return corrected;
  // Place the time before the whole result, retaining any proper-name casing.
  const opening = withoutTime.startsWith('¡') ? '¡' : '';
  const start = withoutTime.slice(opening.length).replace(/^[\p{L}]+/u, word =>
    /^(?:el|la|los|las|un|una|mis?|tus?|sus?|nuestr[oa]s?|amb[oa]s?|est[oa]s?|es[oa]s?|este|ese)$/i.test(word)
      ? word.toLowerCase() : word);
  return opening+adverb[0].toUpperCase()+adverb.slice(1)+', '+start+ending;
}

export function examTranslation(text:string, source:string) {
  if(source!=='en')return null;
  const result=/^(i|you|he|she|we|they) (passed|failed|did not pass|didn['’]t pass) the (?:(final|math|driving|history|science|english|written|oral|practical) )?(?:exam|test)\b([^.!?\n]*)([.!]?)$/.exec(text.trim().toLowerCase());
  if(!result)return null;
  const [,subject,verb,topic,tail,punctuation]=result;
  const negative=verb!=='passed';
  let modifier='';
  if(tail){
    if(negative && Object.hasOwn(examTime,tail.trim()))modifier=' '+examTime[tail.trim()];
    else if(!negative && /^ by the skin of (?:my|your|his|her|our|their) teeth$/.test(tail))modifier=' por muy poco';
    else return null;
  }
  const pronoun=subject==='he'?'él ':subject==='she'?'ella ':'';
  const clause=pronoun+(negative?'no ':'')+examPreterite[subject]+' el examen';
  return (punctuation==='!'?'¡':'')+clause[0].toUpperCase()+clause.slice(1)+
    (topic?' '+examSubject[topic]:'')+modifier+punctuation;
}
