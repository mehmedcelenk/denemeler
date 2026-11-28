import { requestPasswordReset, updatePasswordWithRecoveryToken } from '../../data/supabase-auth-recovery.ts';

let pendingRecoveryToken: string | null = null;

export function parseRecoveryTokenFromHash(hash: string): string | null {
  const params = new URLSearchParams(hash.replace(/^[#?]+/, ''));
  return params.get('type') === 'recovery' ? params.get('access_token') || null : null;
}

export function consumeRecoveryTokenFromLocation(): string | null {
  if (typeof window === 'undefined' || !window.location) return null;
  const token = parseRecoveryTokenFromHash(window.location.hash);
  if (token) {
    pendingRecoveryToken = token;
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
  }
  return token;
}

export function getPendingRecoveryToken(): string | null { return pendingRecoveryToken; }
export function clearPendingRecoveryToken(): void { pendingRecoveryToken = null; }

export async function submitRecovery(mode: 'forgot' | 'reset', onSuccess: () => void): Promise<void> {
  const email = document.getElementById('authEmailInput') as HTMLInputElement;
  const password = document.getElementById('authPasswordInput') as HTMLInputElement;
  const confirm = document.getElementById('authPasswordConfirmInput') as HTMLInputElement;
  const error = document.getElementById('authDialogError');
  const notice = document.getElementById('authNoticeText');
  const button = document.getElementById('btnAuthSubmit') as HTMLButtonElement;
  const fail = (message: string, input?: HTMLInputElement) => {
    if (error) error.textContent = message;
    input?.focus();
  };
  if (mode === 'forgot' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim())) {
    return fail('Lütfen geçerli bir e-posta adresi girin.', email);
  }
  if (mode === 'reset') {
    if (password.value.length < 6) return fail('Şifreniz en az 6 karakter olmalıdır.', password);
    if (password.value !== confirm.value) return fail('Girdiğiniz şifreler eşleşmiyor. Lütfen tekrar kontrol edin.', confirm);
    if (!pendingRecoveryToken) return fail('Şifre sıfırlama bağlantısı geçersiz veya süresi dolmuş.');
  }
  let resetSucceeded = false;
  button.disabled = true;
  button.textContent = 'İşleniyor...';
  if (error) error.textContent = '';
  try {
    const result = mode === 'forgot'
      ? await requestPasswordReset(email.value.trim(), window.location.origin + window.location.pathname)
      : await updatePasswordWithRecoveryToken(pendingRecoveryToken!, password.value);
    if (result.error) return fail(mode === 'forgot' ? 'İstek gönderilemedi. Lütfen daha sonra tekrar deneyin.' : result.error);
    if (mode === 'reset') {
      resetSucceeded = true;
      clearPendingRecoveryToken();
      password.value = '';
      confirm.value = '';
      onSuccess();
    }
    if (notice) {
      notice.textContent = mode === 'forgot'
        ? 'Eğer bu e-posta adresiyle kayıtlı bir hesabınız varsa, şifre sıfırlama bağlantısı gönderildi. Gelen kutunuzu ve spam klasörünü kontrol edin.'
        : 'Şifreniz güncellendi! Yeni şifrenizle giriş yapabilirsiniz.';
      notice.classList.add('is-success');
    }
  } finally {
    button.disabled = false;
    if (button.textContent === 'İşleniyor...' || resetSucceeded) {
      button.textContent = mode === 'forgot' ? 'Sıfırlama Bağlantısı Gönder →' : resetSucceeded ? 'Giriş Yap →' : 'Şifreyi Güncelle →';
    }
  }
}
