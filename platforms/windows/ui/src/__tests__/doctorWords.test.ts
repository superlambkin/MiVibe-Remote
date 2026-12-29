import { describe, expect, it } from "vitest";
import { en, ja, zh } from "../i18n/messages";

/**
 * The keys the doctor of the environment can send.  They are written
 * down here, so a new check without words is noticed at once.
 */
const DOCTOR_KEYS = [
  "doctor.asr",
  "doctor.atvv",
  "doctor.bluetooth",
  "doctor.config",
  "doctor.detail.asr.code",
  "doctor.detail.asr.error",
  "doctor.detail.asr.ok",
  "doctor.detail.atvv.missing",
  "doctor.detail.atvv.ok",
  "doctor.detail.bluetooth.error",
  "doctor.detail.bluetooth.missing",
  "doctor.detail.bluetooth.module",
  "doctor.detail.bluetooth.on",
  "doctor.detail.bluetooth.state",
  "doctor.detail.config.cable",
  "doctor.detail.config.noaddress",
  "doctor.detail.config.novoice",
  "doctor.detail.config.summary",
  "doctor.detail.error",
  "doctor.detail.glasses.idle",
  "doctor.detail.glasses.missing",
  "doctor.detail.glasses.noaddress",
  "doctor.detail.glasses.ok",
  "doctor.detail.microphone.cable",
  "doctor.detail.microphone.unknown",
  "doctor.detail.pairing.missing",
  "doctor.detail.pairing.ok",
  "doctor.detail.privilege.admin",
  "doctor.detail.privilege.normal",
  "doctor.glasses",
  "doctor.hint.asr.log",
  "doctor.hint.asr.start",
  "doctor.hint.asr.wait",
  "doctor.hint.atvv.firmware",
  "doctor.hint.atvv.power",
  "doctor.hint.atvv.winrt",
  "doctor.hint.bluetooth.hardware",
  "doctor.hint.bluetooth.on",
  "doctor.hint.bluetooth.service",
  "doctor.hint.config.defaults",
  "doctor.hint.config.pair",
  "doctor.hint.glasses.address",
  "doctor.hint.glasses.pairing",
  "doctor.hint.log",
  "doctor.hint.microphone.cable",
  "doctor.hint.microphone.unknown",
  "doctor.hint.pairing.again",
  "doctor.hint.pairing.settings",
  "doctor.hint.privilege.admin",
  "doctor.hint.winrt.module",
  "doctor.microphone",
  "doctor.pairing",
  "doctor.privilege",
];

describe("the words of the doctor", () => {
  it("are in every language", () => {
    for (const key of DOCTOR_KEYS) {
      expect(ja[key as keyof typeof ja], key).toBeTruthy();
      expect(zh[key as keyof typeof zh], key).toBeTruthy();
      expect(en[key as keyof typeof en], key).toBeTruthy();
    }
  });

  it("are not the key itself", () => {
    for (const key of DOCTOR_KEYS) {
      expect(ja[key as keyof typeof ja], key).not.toBe(key);
    }
  });
});
