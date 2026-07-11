import { NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';

const DEFAULT_LOCAL_BACKEND_URL = 'http://localhost:8000';
const DEFAULT_DOCKER_BACKEND_URL = 'http://backend:8000';

function normalizeBackendUrl(url: string) {
  return url.trim().replace(/\/+$/, '');
}

function getBackendUrls() {
  return [
    process.env.BACKEND_API_URL,
    process.env.NEXT_PUBLIC_API_URL,
    DEFAULT_LOCAL_BACKEND_URL,
    DEFAULT_DOCKER_BACKEND_URL,
  ]
    .filter((url): url is string => Boolean(url?.trim()))
    .map(normalizeBackendUrl)
    .filter((url, index, urls) => urls.indexOf(url) === index);
}

export async function GET() {
  const backendUrls = getBackendUrls();

  for (const apiUrl of backendUrls) {
    try {
      console.log(`Checking backend health at: ${apiUrl}`);

      const response = await fetch(`${apiUrl}/health`, {
        method: 'GET',
        headers: {
          'Accept': 'application/json',
        },
        cache: 'no-store',
      });

      if (!response.ok) {
        console.error(`Health check failed for ${apiUrl}: status ${response.status}`);
        continue;
      }

      const data = await response.json();

      return NextResponse.json({
        status: 'ok',
        backend: data,
        backendUrl: apiUrl
      });
    } catch (error) {
      console.error(`Health check error for ${apiUrl}:`, error);
    }
  }

  return NextResponse.json(
    {
      status: 'error',
      message: 'Unable to connect to backend'
    },
    { status: 500 }
  );
}
