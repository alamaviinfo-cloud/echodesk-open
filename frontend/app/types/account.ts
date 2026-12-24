/** The answer of a sign-in or refresh; the refresh token itself travels only in an HttpOnly cookie. */
export interface AuthTokens {
  access_token: string;
  access_token_expires: string;
  refresh_token_expires: string;
}

export interface TwoFactorChallenge {
  two_factor_required: true;
  ticket: string;
}

export interface TwoFactorStatus {
  enabled: boolean;
  confirmed_at: string | null;
  recovery_codes_left: number;
  recommended: boolean;
}

export interface TwoFactorSetup {
  secret: string;
  otpauth_uri: string;
}
