export default {
  async fetch(request, env) {
    const response = await env.ASSETS.fetch(request);
    const headers = new Headers(response.headers);
    headers.set('X-Content-Type-Options', 'nosniff');
    headers.set('Referrer-Policy', 'strict-origin-when-cross-origin');
    if ((headers.get('Content-Type') || '').includes('text/html')) {
      headers.set('Content-Security-Policy',
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self' 'sha256-LptLV305cDQQvYH5UghN9KNujjjAqpMCeMuYSaH8RA0='; connect-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'none'");
    }
    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers,
    });
  },
};
