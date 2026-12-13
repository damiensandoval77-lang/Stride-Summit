import { createDeleteAccountHandler } from './handler.ts';
// Built-in server environment values; never included in the static site.
Deno.serve(createDeleteAccountHandler({
  url: Deno.env.get('SUPABASE_URL') || '',
  publishableKey: Deno.env.get('SUPABASE_ANON_KEY') || '',
  serviceRoleKey: Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') || '',
  allowedOrigins: [
    'https://damiensandoval77-lang.github.io',
    'https://stride-summit-verified.modernferret3.chatgpt.site',
  ],
}));
