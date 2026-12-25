import { localized } from "@shared/config";

export const SIGN_UP_STRINGS = localized({
  en: {
    title: "Create your account",
    name: "Full name",
    namePlaceholder: "As colleagues should see it",
    nameMissing: "Enter your name",
    nameInvalid: "Use at most 200 characters, all in one line",
    email: "Work email",
    emailPlaceholder: "name@university.edu",
    emailInvalid: "Enter an email like name@university.edu",
    password: "Password",
    passwordLength:
      "At least 15 characters. A phrase of a few words works well.",
    passwordLongEnough: "Long enough",
    passwordPredictable:
      "Not your email address, one part repeated or a sequence like 123456789012345.",
    passwordTooShort: (length: number) =>
      `Use at least 15 characters. Now it has ${String(length)}.`,
    passwordTooEasy:
      "This password is too easy to guess: it is your email address, one part repeated or a sequence.",
    passwordInvalid: "This password cannot be used. Choose another one.",
    submit: "Create account",
    submitting: "Sending the code…",
    haveAccount: "Already have an account?",
    signIn: "Sign in",
    confirm: {
      title: "Confirm your email",
      sentTo: "We sent a 6-digit code to",
      explanation:
        "It works for 15 minutes. Your account is created when you enter it.",
      code: "Code from the email",
      codeIncomplete: "Enter all 6 digits.",
      codeWrong: "This code is wrong. Check the email and try again.",
      codeExpired: "This code no longer works. Send a new one.",
      submit: "Confirm and open Sample Hub",
      submitting: "Confirming…",
      sendNewCode: "Send a new code",
      sendingNewCode: "Sending a new code…",
      newCodeSent: "We sent a new code. The old one no longer works.",
      noEmail: "No email? Check the spam folder, or",
      changeEmail: "use a different email",
    },
    failed: {
      tooManyEmails: {
        title: "Too many emails to this address",
        explanation:
          "We send at most 5 within an hour. Try again later, up to an hour from now.",
      },
      signUpGone: {
        title: "This sign-up is closed",
        explanation:
          "It was already confirmed or is more than a day old. Sign in, or use a different email to fill in the form again.",
      },
      lostConnection: {
        title: "No connection to Sample Hub",
        explanation: "Check your internet connection, then try again.",
      },
      other: {
        title: "This did not work",
        explanation:
          "Try again. If it keeps happening, tell the person who runs Sample Hub.",
      },
    },
  },
});
