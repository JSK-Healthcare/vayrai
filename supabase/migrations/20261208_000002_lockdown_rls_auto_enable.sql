-- Supabase staging: prevent Data API roles from directly invoking the privileged
-- project-created event-trigger function. The event trigger itself remains.
-- All permissions are revoked from PUBLIC/anon/authenticated, without altering
-- the function body, owner, or the trigger on DDL.
REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated;
