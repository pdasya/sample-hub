import { localized, SHARED_STRINGS } from "@shared/config";

export const SIGN_IN_STRINGS = localized({
  en: {
    title: "Sign in",
    email: "Email",
    password: "Password",
    passwordMissing: "Enter your password",
    forgotPassword: "Forgot password?",
    submit: "Sign in",
    submitting: "Signing in…",
    noAccount: "No account yet?",
    signUp: "Sign up here",
    failed: {
      wrongCredentials: {
        title: "Wrong email or password",
        explanation:
          "Check both and try again. If you signed up but never entered the code from the email, sign up again.",
      },
      tooManyAttempts: {
        title: "Too many attempts",
        explanation:
          "Signing in with this email is blocked for up to 15 minutes, also with the right password. Try again later.",
      },
      other: {
        title: "Signing in did not work",
        explanation: SHARED_STRINGS.tryAgainOrTell,
      },
    },
  },
});
