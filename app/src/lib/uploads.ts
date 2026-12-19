import * as DocumentPicker from 'expo-document-picker';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import { Platform } from 'react-native';

import type { AskAttachment } from './api';

export const MAX_UPLOADS = 4;
const MAX_SIDE = 1600; // photos are resized to this, which keeps uploads quick
const LIMITS: Record<string, number> = { 'application/pdf': 10_000_000, 'text/plain': 300_000, 'text/markdown': 300_000 };

export interface PendingUpload extends AskAttachment {
  id: string;
  kind: 'photo' | 'file';
  previewUri?: string;
}

export class UploadProblem extends Error {}

let counter = 0;
const newId = () => `u${Date.now()}-${counter++}`;

async function readBase64(uri: string): Promise<string> {
  const blob = await (await fetch(uri)).blob();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1] ?? '');
    reader.onerror = () => reject(new UploadProblem("That file couldn't be read. Please try another one."));
    reader.readAsDataURL(blob);
  });
}

/** Turn any photo (including iPhone HEIC) into a JPEG no larger than MAX_SIDE. */
async function preparePhoto(uri: string, name: string, width?: number, height?: number): Promise<PendingUpload> {
  try {
    let image = await ImageManipulator.manipulate(uri).renderAsync();
    const w = width ?? image.width;
    const h = height ?? image.height;
    if (w > MAX_SIDE || h > MAX_SIDE) {
      image = await ImageManipulator.manipulate(image).resize(w >= h ? { width: MAX_SIDE } : { height: MAX_SIDE }).renderAsync();
    }
    const saved = await image.saveAsync({ format: SaveFormat.JPEG, compress: 0.7, base64: true });
    if (!saved.base64) throw new Error('no data');
    const jpgName = name.replace(/\.[^.]+$/, '') + '.jpg';
    return { id: newId(), kind: 'photo', name: jpgName, media_type: 'image/jpeg', data: saved.base64, previewUri: saved.uri };
  } catch {
    const data = await readBase64(uri);
    return { id: newId(), kind: 'photo', name, media_type: 'image/jpeg', data, previewUri: uri };
  }
}

export async function takePhoto(): Promise<PendingUpload[]> {
  const permission = await ImagePicker.requestCameraPermissionsAsync();
  if (!permission.granted) throw new UploadProblem('To take a photo, allow camera access for this app in your phone settings.');
  const result = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 1 });
  if (result.canceled) return [];
  return Promise.all(result.assets.map((a) => preparePhoto(a.uri, a.fileName ?? 'photo.jpg', a.width, a.height)));
}

export async function choosePhotos(room: number): Promise<PendingUpload[]> {
  const result = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ['images'],
    allowsMultipleSelection: room > 1,
    selectionLimit: room,
    quality: 1,
  });
  if (result.canceled) return [];
  return Promise.all(
    result.assets.slice(0, room).map((a) => preparePhoto(a.uri, a.fileName ?? 'photo.jpg', a.width, a.height)),
  );
}

function fileType(name: string, mimeType?: string): string {
  const lower = name.toLowerCase();
  if (lower.endsWith('.md')) return 'text/markdown';
  if (lower.endsWith('.txt')) return 'text/plain';
  if (lower.endsWith('.pdf')) return 'application/pdf';
  return mimeType ?? 'application/octet-stream';
}

export async function chooseFiles(room: number): Promise<PendingUpload[]> {
  const result = await DocumentPicker.getDocumentAsync({
    type: ['application/pdf', 'text/plain', 'text/markdown', 'image/*'],
    multiple: room > 1,
    copyToCacheDirectory: true,
  });
  if (result.canceled) return [];
  const out: PendingUpload[] = [];
  for (const asset of result.assets.slice(0, room)) {
    const type = fileType(asset.name, asset.mimeType);
    if (type.startsWith('image/')) {
      out.push(await preparePhoto(asset.uri, asset.name));
      continue;
    }
    const limit = LIMITS[type];
    if (!limit) throw new UploadProblem(`"${asset.name}" isn't a PDF, text file or photo, so I can't read it.`);
    if (asset.size && asset.size > limit) {
      throw new UploadProblem(`"${asset.name}" is too large. ${type === 'application/pdf' ? 'PDFs' : 'Text files'} can be up to ${limit >= 1_000_000 ? `${limit / 1_000_000} MB` : `${limit / 1000} KB`}.`);
    }
    out.push({ id: newId(), kind: 'file', name: asset.name, media_type: type, data: await readBase64(asset.uri) });
  }
  return out;
}

export const canUseCamera = Platform.OS !== 'web';
