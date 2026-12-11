// C_A Shield website Firebase config.
// These are public web-app identifiers, NOT secrets: security is enforced
// by Firebase Auth + Firestore rules, not by hiding these values. The
// same values are already published in firebase_config.json at the repo
// root, so committing this file adds no new exposure. It must be in the
// repo so a GitHub-connected Netlify deploy (caoos.netlify.app) includes it.
export default {
  apiKey: "AIzaSyA6F4G0yVFWNEaynsfDBM9qVbPWqc0bzrM",
  authDomain: "pixelcloudarchive.firebaseapp.com",
  databaseURL: "https://pixelcloudarchive-default-rtdb.europe-west1.firebasedatabase.app/",
  projectId: "pixelcloudarchive",
  storageBucket: "pixelcloudarchive.firebasestorage.app",
  messagingSenderId: "587541372480",
  appId: "1:587541372480:web:f4ec190efcf9ebf9e189a5",
};
