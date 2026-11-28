ALTER TABLE public.user_profiles ADD COLUMN IF NOT EXISTS account_role text NOT NULL DEFAULT 'student';

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = 'public.user_profiles'::regclass AND conname = 'chk_user_profiles_account_role') THEN
    ALTER TABLE public.user_profiles ADD CONSTRAINT chk_user_profiles_account_role CHECK (account_role IN ('student', 'teacher'));
  END IF;
END $$;
