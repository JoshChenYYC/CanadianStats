import { useState } from 'react';
import { generateText, TextGenerationRequest, TextGenerationResponse } from '@/services/llm';

export default function TextGenerator() {
  const [prompt, setPrompt] = useState('');
  const [response, setResponse] = useState<TextGenerationResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [settings, setSettings] = useState<Omit<TextGenerationRequest, 'prompt'>>({
    model: 'gpt-3.5-turbo',
    max_tokens: 500,
    temperature: 0.7,
    provider: 'openai',
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prompt.trim()) return;

    try {
      setIsLoading(true);
      setError(null);
      setResponse(null);

      const request: TextGenerationRequest = {
        prompt,
        ...settings,
      };

      const result = await generateText(request);
      setResponse(result);
    } catch (err: any) {
      setError(err.message || 'Failed to generate text');
    } finally {
      setIsLoading(false);
    }
  };

  const handleSettingChange = (key: keyof typeof settings, value: any) => {
    setSettings({ ...settings, [key]: value });
  };

  return (
    <div className="mx-auto max-w-3xl">
      <div className="section-heading">
        <p className="eyebrow">Workspace tool</p>
        <h2>AI text generation</h2>
        <p className="section-copy">
          Use this area for quick prompt tests without leaving the app.
        </p>
      </div>

      <form onSubmit={handleSubmit}>
        <div className="mb-4">
          <label htmlFor="prompt" className="mb-1 block text-sm font-medium text-[var(--ink)]">
            Prompt
          </label>
          <textarea
            id="prompt"
            rows={4}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Enter your prompt here..."
            className="input min-h-32 w-full py-2"
            required
          />
        </div>

        <div className="mb-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label htmlFor="provider" className="mb-1 block text-sm font-medium text-[var(--ink)]">
              Provider
            </label>
            <select
              id="provider"
              value={settings.provider}
              onChange={(e) => handleSettingChange('provider', e.target.value)}
              className="input w-full py-2"
            >
              <option value="openai">OpenAI</option>
              <option value="anthropic">Anthropic (Claude)</option>
            </select>
          </div>

          <div>
            <label htmlFor="model" className="mb-1 block text-sm font-medium text-[var(--ink)]">
              Model
            </label>
            <select
              id="model"
              value={settings.model}
              onChange={(e) => handleSettingChange('model', e.target.value)}
              className="input w-full py-2"
            >
              {settings.provider === 'openai' ? (
                <>
                  <option value="gpt-3.5-turbo">GPT-3.5 Turbo</option>
                  <option value="gpt-4">GPT-4</option>
                </>
              ) : (
                <>
                  <option value="claude-3-sonnet-20240229">Claude 3 Sonnet</option>
                  <option value="claude-3-opus-20240229">Claude 3 Opus</option>
                </>
              )}
            </select>
          </div>

          <div>
            <label htmlFor="temperature" className="mb-1 block text-sm font-medium text-[var(--ink)]">
              Temperature: {settings.temperature}
            </label>
            <input
              type="range"
              id="temperature"
              min="0"
              max="1"
              step="0.1"
              value={settings.temperature}
              onChange={(e) => handleSettingChange('temperature', parseFloat(e.target.value))}
              className="w-full accent-[var(--accent)]"
            />
          </div>

          <div>
            <label htmlFor="max_tokens" className="mb-1 block text-sm font-medium text-[var(--ink)]">
              Max Tokens: {settings.max_tokens}
            </label>
            <input
              type="range"
              id="max_tokens"
              min="50"
              max="2000"
              step="50"
              value={settings.max_tokens}
              onChange={(e) => handleSettingChange('max_tokens', parseInt(e.target.value))}
              className="w-full accent-[var(--accent)]"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isLoading || !prompt.trim()}
            className="btn btn-primary"
          >
            {isLoading ? 'Generating...' : 'Generate Text'}
          </button>
        </div>
      </form>

      {error && <div className="notice-error mt-4">{error}</div>}

      {response && (
        <div className="mt-6">
          <h3 className="mb-2 text-lg font-medium text-gray-900">Response</h3>
          <div className="whitespace-pre-wrap rounded-xl border border-[var(--line)] bg-[rgba(255,255,255,0.82)] p-4">
            {response.text}
          </div>

          <div className="mt-2 text-xs text-[var(--muted)]">
            Model: {response.model} / Tokens: {response.usage.total_tokens} ({response.usage.prompt_tokens} prompt, {response.usage.completion_tokens} completion)
          </div>
        </div>
      )}
    </div>
  );
}
