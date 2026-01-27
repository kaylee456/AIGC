export interface TextToVideoPayload {
  prompt: string;
  size?: string;
  negativePrompt?: string;
}

export interface ImageToVideoPayload extends TextToVideoPayload {
  image: File;
}

export interface VideoResponse {
  output_path: string;
  output_filename: string;
  source_filename: string;
  resolution: string;
  prompt: string;
  negative_prompt: string;
  input_image?: string | null;
}

const DEFAULT_BASE_URL = 'http://localhost:8092';

const resolveBaseUrl = () => {
  const envUrl = (import.meta as { env?: Record<string, string> }).env?.VITE_WAN_API_BASE_URL;
  const baseUrl = envUrl?.trim() ? envUrl : DEFAULT_BASE_URL;
  return baseUrl.replace(/\/$/, '');
};

const BASE_URL = resolveBaseUrl();

const parseErrorMessage = async (response: Response) => {
  try {
    const data = await response.json();
    if (data?.detail) {
      return String(data.detail);
    }
  } catch (error) {
    // ignore
  }
  return `请求失败 (${response.status})`;
};

export const getWanFileUrl = (filename: string) =>
  `${BASE_URL}/outputs/${encodeURIComponent(filename)}`;

export const submitTextToVideo = async (payload: TextToVideoPayload): Promise<VideoResponse> => {
  const response = await fetch(`${BASE_URL}/generate/text`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      prompt: payload.prompt,
      size: payload.size ?? '1280*704',
      negative_prompt: payload.negativePrompt ?? '',
    }),
  });

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new Error(message);
  }

  return response.json();
};

export const submitImageToVideo = async (payload: ImageToVideoPayload): Promise<VideoResponse> => {
  const formData = new FormData();
  formData.append('image', payload.image);
  formData.append('prompt', payload.prompt);
  formData.append('size', payload.size ?? '1280*704');
  formData.append('negative_prompt', payload.negativePrompt ?? '');

  const response = await fetch(`${BASE_URL}/generate/image`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new Error(message);
  }

  return response.json();
};
