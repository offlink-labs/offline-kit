import {test} from 'node:test';
import assert from 'node:assert/strict';
import {correctExamResult, translationPhrasing, paymentTranslation, examTranslation} from '../src/translationPhrasing.ts';

test('references repeat a single loaned object across two sentences', ()=>{
  assert.equal(translationPhrasing("She lent me a hat. I'll return it tomorrow.", 'en'),
    "She lent me a hat. I'll return the hat tomorrow.");
  const ambiguous = 'She lent me a pen and a pencil. I will return it tomorrow.';
  assert.equal(translationPhrasing(ambiguous,'en'), ambiguous);
});

test('payment offer respects context and punctuation', ()=>{
  assert.equal(paymentTranslation('Keep the change, please!', 'en'), '¡Quédate con el cambio, por favor!');
  assert.equal(paymentTranslation('Keep the change of clothes in the car.', 'en'), null);
  assert.equal(paymentTranslation('Keep the change.', 'es'), null);
});

test('Spanish accidental action requires a portable object and a location', ()=>{
  assert.match(translationPhrasing('Se te quedó la mochila en casa.', 'es'), /dejaste accidentalmente la mochila/);
  for(const literal of ['Se me quedó mirando.', 'Se me quedó el teléfono sin batería.', 'Me cortaron el pelo.']){
    assert.equal(translationPhrasing(literal,'es'),literal);
  }
});

test('monetary paraphrase preserves the payer and leaves literal injuries alone', ()=>{
  assert.equal(translationPhrasing('Our flights will cost us an arm and a leg.','en'),
    'Our flights will cost us a lot of money.');
  const injury='The accident cost him an arm and a leg.';
  assert.equal(translationPhrasing(injury,'en'),injury);
});

test('a purchased item and a following action retain their subjects', ()=>{
  assert.equal(translationPhrasing('She bought a new red skirt. I washed it.','en'),
    'She bought a new red skirt, which I washed.');
  for(const source of ['She bought a shirt and a towel. I washed it.',
                       'She bought a shirt. I washed its sleeves.']){
    assert.equal(translationPhrasing(source,'en'),source);
  }
});

test('assessment results distinguish passing a test from handing it to someone', ()=>{
  assert.equal(examTranslation('We passed the final exam by the skin of our teeth.','en'),
    'Aprobamos el examen final por muy poco.');
  for(const source of ['I passed the exam paper to a friend.', 'Did I pass the exam?',
                       'I did not pass the exam paper.']){
    assert.equal(examTranslation(source,'en'),null);
  }
});

test('expense context stays within its sentence', ()=>{
  assert.equal(translationPhrasing('The crash cost him an arm and a leg. That membership costs an arm and a leg.','en'),
    'The crash cost him an arm and a leg. That membership costs a lot of money.');
  assert.equal(translationPhrasing('The explosion cost an arm and a leg.','en'),
    'The explosion cost an arm and a leg.');
});

test('completed negative results agree with all six subjects', ()=>{
  for(const [subject,expected] of Object.entries({
    I:'No aprobé', You:'No aprobaste', He:'Él no aprobó', She:'Ella no aprobó', We:'No aprobamos', They:'No aprobaron'
  })){
    for(const verb of ['did not pass',"didn't pass",'didn’t pass','failed']){
      assert.equal(examTranslation(subject+' '+verb+' the oral test yesterday!','en'),
        '¡'+expected+' el examen oral ayer!');
    }
  }
});

test('exam-result rule preserves scope and explicit time', ()=>{
  assert.equal(examTranslation('They did not pass the final exam on Wednesday.','en'),
    'No aprobaron el examen final el miércoles.');
  for(const source of ['I did not pass the exam every year.', 'Did he not pass the test?',
                       'I did not fail the exam.', 'They did not pass the test results to us.',
                       'We have not passed the test yet.', 'If she failed the exam, she could retake it.']){
    assert.equal(examTranslation(source,'en'),null);
  }
});

test('detaches a misplaced exam date and preserves the subject and result', ()=>{
  assert.equal(correctExamResult('The students didn’t pass the exam yesterday.','en','Los estudiantes no aprobaron el examen de ayer.'),
    'Ayer, los estudiantes no aprobaron el examen.');
  assert.equal(correctExamResult('My younger sister failed the written test last week.','en','Mi hermana no aprobó la prueba escrita de la semana pasada.'),
    'La semana pasada, mi hermana no aprobó la prueba escrita.');
  assert.equal(correctExamResult('The candidate failed the exam yesterday!','en','¡La candidata no aprobó el examen de ayer!'),
    '¡Ayer, la candidata no aprobó el examen!');
  assert.equal(correctExamResult('Both pilots failed the test on Friday.','en','Ambos pilotos no aprobaron la prueba del viernes.'),
    'El viernes, ambos pilotos no aprobaron la prueba.');
});

test('preserves correct verb attachment and explicit exam dates', ()=>{
  const correct='El estudiante no aprobó el examen ayer.';
  assert.equal(correctExamResult("The student didn't pass the exam yesterday.",'en',correct),correct);
  const model='Los estudiantes no aprobaron el examen de ayer.';
  for(const input of ["The students didn't pass yesterday's exam.","The students didn't pass the exam from yesterday.",
                      "The teacher said the students didn't pass the exam yesterday."]){
    assert.equal(correctExamResult(input,'en',model),model);
  }
});

test('finite exam verb agrees with the subject and retains the event time', ()=>{
  assert.equal(correctExamResult("The applicants didn't pass the exam yesterday.",'en','Los solicitantes no aprobaros el examen ayer.'),
    'Los solicitantes no aprobaron el examen ayer.');
  assert.equal(correctExamResult('The new candidate failed the exam yesterday.','en','La nueva candidata no aprobaron el examen de ayer.'),
    'Ayer, la nueva candidata no aprobó el examen.');
  assert.equal(correctExamResult('My cousins failed the oral test last week.','en','La semana pasada, mis primos fallaros en la prueba oral.'),
    'La semana pasada, mis primos fallaron en la prueba oral.');
  assert.equal(correctExamResult('The mechanics failed the practical exam on Tuesday.','en','La mecánica no aprobó el examen práctico el martes.'),
    'Los mecánicos no aprobaron el examen práctico el martes.');
  assert.equal(correctExamResult('Both candidates failed the written test.','en','Ambas candidatas no aprobó la prueba escrita.'),
    'Ambas candidatas no aprobaron la prueba escrita.');
});

test('preserves infinitives, embedded clauses, and dates belonging to the exam', ()=>{
  for(const [source,output] of [
    ['We want to approve you.','Queremos aprobaros.'],
    ['The tutor said the applicants failed the test.','El tutor dijo que los solicitantes no aprobaron la prueba.'],
    ["The applicants failed yesterday's exam.",'Los solicitantes no aprobaron el examen de ayer.']
  ])assert.equal(correctExamResult(source,'en',output),output);
});
