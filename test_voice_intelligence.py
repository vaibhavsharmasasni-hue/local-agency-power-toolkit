# -*- coding: utf-8 -*-
from app.services.voice.multilingual import INDEPENDENT_EVAL_DATASET, run_independent_evaluation, detect_intent, extract_numbers, extract_currency, format_for_tts, detect_barge_in, InterruptionState, evaluate_audio_preprocessor

print('Testing format_for_tts:')
print(repr(format_for_tts('The cost is 50000 and 15 percent discount')))
print(repr(format_for_tts('hamare paas 5 lakh rupaye ka budget hai')))

print('Testing detect_barge_in:')
print('Low level:', detect_barge_in(0.1))
print('High level:', detect_barge_in(0.5))

print('Testing InterruptionState:')
state = InterruptionState()
print('Initial:', state.is_speaking, state.is_interrupted, state.conversation_state)
state.mark_speaking()
print('Speaking:', state.is_speaking, state.is_interrupted, state.conversation_state)
state.mark_interrupted(1.0)
print('Interrupted:', state.is_speaking, state.is_interrupted, state.conversation_state)
state.mark_resumed()
print('Resumed:', state.is_speaking, state.is_interrupted, state.conversation_state)

print('Testing evaluate_audio_preprocessor:')
print(evaluate_audio_preprocessor([]))
print(evaluate_audio_preprocessor([0.01] * 1000))

result = run_independent_evaluation(detect_intent, extract_numbers, extract_currency)
print('Independent evaluation:')
print('  Intent Accuracy:', result['intent_accuracy'])
print('  Number Accuracy:', result['number_accuracy'])
print('  Currency Accuracy:', result['currency_accuracy'])
print('  Meets Targets:', result['meets_targets'])