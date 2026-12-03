# Notas para los revisores de Apple y Google

Se pegan en **App Store Connect → App Review Information → Notes** y en
**Google Play Console → App content → App access**. En inglés, que es lo que
leen los revisores.

## Cuenta de prueba

**TODO:** crea una cuenta real para la revisión (con un email tuyo, no la
publiques en el repo) y añade unos hábitos. Apple pide credenciales aunque
haya modo demo. Rellena:

- Email: `TODO`
- Contraseña: `TODO` (escríbela solo en App Store Connect / Play Console)

## Texto para pegar

```text
Thank you for reviewing Habits.

HOW TO TEST
- Fastest: tap "Probar demo" (Try demo) on the first screen. It creates a
  temporary account with 6 weeks of sample data (deleted automatically after
  24 hours). No sign-up needed.
- Or sign in with the review account:
  Email: <TODO>
  Password: <TODO>
- Or tap "Usar sin cuenta" (Use without an account): everything is stored on
  the device and works offline.

The app UI is in Spanish. Main screens: "Hoy" (Today: tap a habit to check
it), "Historial" (History: streaks and a 6-month calendar), "Hábitos"
(Habits: create, edit, archive, delete).

FEATURES THAT USE DEVICE CAPABILITIES
- Local notifications: edit a habit ("Hábitos" > "Editar") and set
  "Recordatorio diario" (daily reminder). Permission is requested only then.
  Notifications are scheduled locally; there is no push server.
- Sharing: "Historial" > "Compartir" creates a streak image on the device
  and opens the system share sheet.
- Haptics when checking a habit.

ACCOUNT DELETION (Guideline 5.1.1(v))
Settings (gear icon, top right) > "Tus datos" > "Borrar cuenta". The user
types their password and the word BORRAR; the account and all its data are
deleted immediately. Also documented at
https://habitrackercarlos.netlify.app/borrar-cuenta.html

DATA AND PRIVACY
- No ads, no third-party analytics, no tracking, no in-app purchases.
- Data export: Settings > "Tus datos" > "Exportar mis datos" (JSON).
- Privacy policy: https://habitrackercarlos.netlify.app/privacidad.html

NOTE: the backend runs on a free hosting plan that sleeps when idle. The
first request after a while can take up to ~50 seconds; the app shows a
"waking up the server" message meanwhile.
```

## Cifrado (export compliance)

La app solo usa el HTTPS del sistema operativo, que está exento. Por eso
`ios/App/App/Info.plist` lleva `ITSAppUsesNonExemptEncryption = false`, y
App Store Connect no pregunta por el cifrado en cada subida.
