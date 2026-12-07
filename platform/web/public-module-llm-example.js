export const MODULE_LLM_EXAMPLE_ID = 'module-llm';
export const MODULE_LLM_EXAMPLE_BOARD = 'm5stack-cores3';

const example = Object.freeze({
  attachment: MODULE_LLM_EXAMPLE_ID,
  board: MODULE_LLM_EXAMPLE_BOARD,
  name: 'Module LLM 语音助手',
  url: new URL('./fixtures/cores3-module-llm/llm_voice_assistant.py.txt', import.meta.url).href,
  bytes: 2719,
  sha256: '3cc6bf8a673dbda228f8fea2aea24de8448d664faa7ec73487bc54867fdac10d',
});

export function moduleLlmExample(id) {
  return id === MODULE_LLM_EXAMPLE_ID ? example : null;
}
