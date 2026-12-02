import { z } from 'zod';

export const PASSWORD_MIN = 10;

const email = z.string().trim().min(1, 'Enter your email').email('Enter a valid email address');
const password = z
  .string()
  .min(PASSWORD_MIN, `Use at least ${PASSWORD_MIN} characters`)
  .max(128, 'Use at most 128 characters');

export const loginSchema = z.object({
  email,
  password: z.string().min(1, 'Enter your password'),
});
export type LoginValues = z.infer<typeof loginSchema>;

export const registerSchema = z
  .object({
    full_name: z.string().trim().min(1, 'Enter your name').max(120, 'Name is too long'),
    email,
    password,
    confirm_password: z.string(),
    accept: z.boolean().refine((v) => v, 'Please accept to continue'),
  })
  .refine((v) => v.password === v.confirm_password, {
    path: ['confirm_password'],
    message: 'Passwords do not match',
  });
export type RegisterValues = z.infer<typeof registerSchema>;

export const forgotSchema = z.object({ email });
export type ForgotValues = z.infer<typeof forgotSchema>;

export const resetSchema = z
  .object({
    new_password: password,
    confirm_password: z.string(),
  })
  .refine((v) => v.new_password === v.confirm_password, {
    path: ['confirm_password'],
    message: 'Passwords do not match',
  });
export type ResetValues = z.infer<typeof resetSchema>;

/** Safe internal redirect target from ?next= (prevents open redirects). */
export function safeNext(next: string | null, fallback: string): string {
  if (!next) return fallback;
  try {
    const decoded = decodeURIComponent(next);
    if (decoded.startsWith('/') && !decoded.startsWith('//') && !decoded.startsWith('/\\')) return decoded;
  } catch {
    /* ignore */
  }
  return fallback;
}
