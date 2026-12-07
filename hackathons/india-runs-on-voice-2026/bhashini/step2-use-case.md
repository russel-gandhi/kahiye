Kahiye is a voice AI that joins a medical teleconsultation as one more participant, so that every patient is heard in their own language. We are building it as a proof of concept for the "India Runs on Voice" hackathon organised by Scaler and Wispr Flow.

The problem: India's government telemedicine service, eSanjeevani, handles about 2.5 to 3 lakh consultations a day, and 93% of them are assisted. A health worker at a village health centre sits with the patient and calls a doctor at a hub hospital. The patient, the doctor and the family often do not share a language. A patient describing her symptoms in Bhojpuri is translated in a rush by the health worker, answers get lost, and important questions such as current medicines or allergies are never asked. Bhojpuri has over 5 crore speakers, yet mainstream commercial speech APIs do not support it. Bhashini is the only platform we found that offers Bhojpuri speech recognition, translation and speech synthesis.

How we will use the Bhashini APIs:
1. ASR: each participant speaks into their own audio track. When the patient speaks Bhojpuri, our backend sends the audio to Bhashini ASR and stores the transcript with the speaker, role and original text.
2. NMT: the Bhojpuri transcript is translated into Hindi or English so the doctor can read it, and the doctor's questions are translated back into Bhojpuri so the patient understands them. Hindi and English are also used as pivot languages for Gujarati, Marathi and Kannada speakers in the same consultation.
3. TTS: when Kahiye needs to speak to the patient, for example to re-ask a question she did not understand, it generates Bhojpuri speech with Bhashini TTS. After the call, it creates a short voice note in Bhojpuri for the family explaining the next steps.

All Bhashini calls are made from our backend server. The API key is stored in server-side environment variables and is never exposed in the browser. We will cache the pipeline configuration per session and only make compute calls during the consultation.

Kahiye never diagnoses or prescribes. It only listens, asks, translates and summarises; every medical decision stays with the doctor.

Expected usage: low volume. This is a proof of concept used by our two-person team and hackathon judges for development, testing and demos, with no charges to end users. We will contact the Bhashini team about a paid plan before any production use.

We also plan to evaluate Bhojpuri ASR and translation on consultation-style audio clips, measuring accuracy and latency, and we are happy to share these findings with the Bhashini team.
