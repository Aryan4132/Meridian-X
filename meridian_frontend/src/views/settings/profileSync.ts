export const SECRET_STORAGE_KEYS = [
  'GROQ_API_KEY',
  'OPENROUTER_API_KEY',
  'MISTRAL_API_KEY',
  'OPENAI_API_KEY',
  'ANTHROPIC_API_KEY',
  'GEMINI_API_KEY',
  'DEEPSEEK_API_KEY',
  'CUSTOM_LLM_API_KEY',
  'ELEVENLABS_API_KEY',
  'DEEPGRAM_API_KEY',
  'TAVILY_API_KEY',
  'DISCORD_BOT_TOKEN',
  'TELEGRAM_BOT_TOKEN',
  'SMTP_PASSWORD',
  'MONGODB_URI',
] as const;

export function clearLegacySecretStorage(): void {
  SECRET_STORAGE_KEYS.forEach((key) => localStorage.removeItem(key));
}
