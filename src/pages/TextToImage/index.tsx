import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Button, Card, Col, Divider, Input, Progress, Row, Space, Tabs, Typography, Upload } from 'antd';
import { PlayCircleOutlined, UploadOutlined } from '@ant-design/icons';
import type { UploadFile } from 'antd/es/upload/interface';
import { usePageState } from '../../../contexts/PageStateContext';
import { getWanFileUrl, submitImageToVideo, submitTextToVideo } from '../../../services/wan';
import './style.css';

const { Title, Text } = Typography;

const PAGE_KEY = 'text-to-image';

const PROMPT_EXAMPLES = [
  'Two anthropomorphic cats in comfy boxing gear and bright gloves fight intensely on a spotlighted stage',
  'A majestic dragon soaring through cloudy skies, breathing fire, cinematic lighting, 4k quality',
  'A futuristic cityscape at night with neon lights and flying cars, cyberpunk style',
];

const SIZE_OPTIONS = ['1280*704', '1024*576', '768*432', '640*360'];

type JobStatus = 'idle' | 'running' | 'completed' | 'failed';

const resolveOutputName = (response: unknown) => {
  const data = response as Record<string, unknown>;
  const outputName =
    (typeof data['outputName'] === 'string' && data['outputName']) ||
    (typeof data['output_name'] === 'string' && data['output_name']) ||
    (typeof data['output_filename'] === 'string' && data['output_filename']) ||
    (typeof data['outputFilename'] === 'string' && data['outputFilename']) ||
    '';
  return outputName;
};

export default function TextToImage() {
  const { state: savedState, save } = usePageState(PAGE_KEY);
  const [activeTab, setActiveTab] = useState<'t2v' | 'i2v'>(savedState?.activeTab ?? 't2v');
  const [prompt, setPrompt] = useState(savedState?.prompt ?? '');
  const [negativePrompt, setNegativePrompt] = useState(savedState?.negativePrompt ?? '');
  const [size, setSize] = useState(savedState?.size ?? '1280*704');
  const [imageFile, setImageFile] = useState<File | null>(null);

  const [status, setStatus] = useState<JobStatus>(savedState?.status ?? 'idle');
  const [progress, setProgress] = useState<number>(savedState?.progress ?? 0);
  const [message, setMessage] = useState<string>(savedState?.message ?? '');
  const [outputName, setOutputName] = useState<string | null>(savedState?.outputName ?? null);
  const [error, setError] = useState<string | null>(savedState?.error ?? null);
  const [isSubmitting, setIsSubmitting] = useState(savedState?.isSubmitting ?? false);

  const saveState = useCallback(() => {
    save({
      activeTab,
      prompt,
      negativePrompt,
      size,
      status,
      progress,
      message,
      outputName,
      error,
      isSubmitting,
      timestamp: Date.now(),
    });
  }, [
    save,
    activeTab,
    prompt,
    negativePrompt,
    size,
    status,
    progress,
    message,
    outputName,
    error,
    isSubmitting,
  ]);

  useEffect(() => {
    const timer = setTimeout(saveState, 500);
    return () => clearTimeout(timer);
  }, [saveState]);

  useEffect(() => {
    return () => {
      saveState();
    };
  }, [saveState]);

  const handleImageChange = (fileList: UploadFile[]) => {
    const nextFile = fileList[0]?.originFileObj as File | undefined;
    setImageFile(nextFile ?? null);
  };

  const handleSubmit = async () => {
    if (!prompt.trim()) {
      setError('请输入视频描述');
      return;
    }
    if (activeTab === 'i2v' && !imageFile) {
      setError('请上传图片');
      return;
    }
    setError(null);
    setIsSubmitting(true);
    setStatus('running');
    setProgress(0);
    setMessage('视频生成中，请耐心等待（约 2-5 分钟）...');
    setOutputName(null);

    try {
      const response =
        activeTab === 't2v'
          ? await submitTextToVideo({ prompt, negativePrompt, size })
          : await submitImageToVideo({ image: imageFile as File, prompt, negativePrompt, size });

      const nextOutputName = resolveOutputName(response);
      if (!nextOutputName) {
        throw new Error('服务未返回视频文件名');
      }
      setOutputName(nextOutputName);
      setStatus('completed');
      setProgress(100);
      setMessage('生成完成');
    } catch (err) {
      setStatus('failed');
      setProgress(0);
      setMessage('生成失败');
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('提交失败');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  const videoUrl = useMemo(() => (outputName ? getWanFileUrl(outputName) : null), [outputName]);

  const progressStatus = useMemo(() => {
    if (status === 'failed') {
      return 'exception' as const;
    }
    if (status === 'completed') {
      return 'success' as const;
    }
    if (status === 'running') {
      return 'active' as const;
    }
    return 'normal' as const;
  }, [status]);

  return (
    <div className="text-to-image-page">
      <div className="page-header">
        <Title level={3}>视频生成（Wan2.2）</Title>
        <Text>支持文生视频与图生视频，生成时间约 2-5 分钟。</Text>
      </div>

      {error && (
        <Alert
          type="error"
          message="操作失败"
          description={error}
          showIcon
          style={{ marginBottom: 16 }}
        />
      )}

      <Row gutter={[24, 24]}>
        <Col xs={24} lg={10}>
          <Card className="config-card" title="输入与参数">
            <Tabs
              activeKey={activeTab}
              onChange={(key) => setActiveTab(key as 't2v' | 'i2v')}
              items={[
                { key: 't2v', label: '文生视频' },
                { key: 'i2v', label: '图生视频' },
              ]}
            />

            <Space direction="vertical" size="middle" style={{ width: '100%' }}>
              {activeTab === 'i2v' && (
                <Upload
                  accept="image/*"
                  maxCount={1}
                  beforeUpload={() => false}
                  onChange={(info) => handleImageChange(info.fileList)}
                >
                  <Button icon={<UploadOutlined />}>上传图片</Button>
                </Upload>
              )}

              <Input.TextArea
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                rows={4}
                placeholder="描述你想生成的视频内容..."
                className="prompt-input"
              />

              <Input.TextArea
                value={negativePrompt}
                onChange={(event) => setNegativePrompt(event.target.value)}
                rows={2}
                placeholder="负面提示词（可选）"
                className="prompt-input"
              />

              <select value={size} onChange={(event) => setSize(event.target.value)} className="select-input">
                {SIZE_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>

              <Button
                type="primary"
                icon={<PlayCircleOutlined />}
                loading={isSubmitting}
                onClick={handleSubmit}
                block
              >
                开始生成
              </Button>

              <Divider />

              <div className="quick-prompts">
                <Text type="secondary">示例提示词</Text>
                <Space wrap style={{ marginTop: 8 }}>
                  {PROMPT_EXAMPLES.map((example) => (
                    <Button key={example} size="small" onClick={() => setPrompt(example)}>
                      使用示例
                    </Button>
                  ))}
                </Space>
              </div>
            </Space>
          </Card>
        </Col>

        <Col xs={24} lg={14}>
          <Card className="result-card" title="生成结果">
            {status !== 'idle' && (
              <Space direction="vertical" size="small" style={{ width: '100%' }}>
                <Text>{message || '等待生成结果...'}</Text>
                <Progress percent={Math.round(progress)} status={progressStatus} />
              </Space>
            )}

            <Divider />

            {videoUrl ? (
              <div className="video-result">
                <video src={videoUrl} controls style={{ width: '100%' }} />
                <Button href={videoUrl} style={{ marginTop: 12 }} block>
                  下载视频
                </Button>
              </div>
            ) : (
              <div className="empty-result">
                <Text type="secondary">尚无生成结果</Text>
              </div>
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}
