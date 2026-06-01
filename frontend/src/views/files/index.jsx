import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  AlertIcon,
  Badge,
  Box,
  Button,
  Code,
  Flex,
  HStack,
  Heading,
  Progress,
  SimpleGrid,
  Spinner,
  Stat,
  StatLabel,
  StatNumber,
  Text,
  VStack,
  useColorModeValue,
  useToast,
} from '@chakra-ui/react';
import { useDropzone } from 'react-dropzone';
import { MdAttachFile, MdDelete, MdDescription, MdRefresh, MdUploadFile } from 'react-icons/md';

import {
  analyzeFileArtifact,
  deleteFileArtifact,
  getFileMarkdown,
  getFileSummary,
  listFileArtifacts,
  reprocessFileArtifact,
  uploadFileArtifact,
} from 'api/vulnradar';

const bytes = (value) => {
  if (!value) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / (1024 ** index)).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
};

function CardBox({ children, ...props }) {
  const bg = useColorModeValue('white', 'navy.800');
  return (
    <Box bg={bg} borderRadius="22px" shadow="14px 17px 40px 4px rgba(112,144,176,0.08)" p={5} border="1px solid" borderColor={useColorModeValue('gray.100', 'whiteAlpha.100')} {...props}>
      {children}
    </Box>
  );
}

function EmptyState({ title, text }) {
  return (
    <Flex direction="column" align="center" justify="center" py={14} color="gray.500" textAlign="center">
      <Box fontSize="36px" mb={3}><MdDescription /></Box>
      <Text fontWeight="800">{title}</Text>
      <Text fontSize="sm" maxW="420px" mt={1}>{text}</Text>
    </Flex>
  );
}

export default function FileIntelligence() {
  const [files, setFiles] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [markdown, setMarkdown] = useState('');
  const [summary, setSummary] = useState('');
  const [analysis, setAnalysis] = useState('');
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const toast = useToast();
  const borderColor = useColorModeValue('gray.200', 'whiteAlpha.200');
  const muted = useColorModeValue('gray.500', 'gray.400');
  const panelBg = useColorModeValue('gray.50', 'whiteAlpha.50');
  const codeBg = useColorModeValue('gray.900', 'blackAlpha.500');

  const selectedFile = useMemo(() => files.find((item) => item.id === selectedId), [files, selectedId]);

  const loadFiles = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await listFileArtifacts();
      setFiles(data);
      setSelectedId((current) => current || data[0]?.id || '');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadFiles();
  }, [loadFiles]);

  useEffect(() => {
    if (!selectedId) {
      setMarkdown('');
      setSummary('');
      setAnalysis('');
      return;
    }

    let cancelled = false;
    async function loadDetail() {
      try {
        const [markdownResponse, summaryResponse] = await Promise.all([
          getFileMarkdown(selectedId),
          getFileSummary(selectedId),
        ]);
        if (!cancelled) {
          setMarkdown(markdownResponse.markdown || '');
          setSummary(summaryResponse.summary || '');
          setAnalysis('');
        }
      } catch (err) {
        if (!cancelled) {
          setMarkdown('');
          setSummary('');
          setAnalysis('');
          toast({ title: 'Unable to load file intelligence', description: err.message, status: 'error' });
        }
      }
    }

    loadDetail();
    return () => {
      cancelled = true;
    };
  }, [selectedId, toast]);

  const onDrop = useCallback(async (acceptedFiles) => {
    if (acceptedFiles.length === 0) return;
    setUploading(true);
    setProgress(0);
    setError('');
    try {
      let lastUploaded = null;
      for (const file of acceptedFiles) {
        lastUploaded = await uploadFileArtifact(file, (event) => {
          if (event.total) setProgress(Math.round((event.loaded * 100) / event.total));
        });
      }
      toast({ title: 'File intelligence created', status: 'success' });
      await loadFiles();
      if (lastUploaded?.id) setSelectedId(lastUploaded.id);
    } catch (err) {
      setError(err.message);
      toast({ title: 'Upload rejected', description: err.message, status: 'error' });
    } finally {
      setUploading(false);
      setProgress(0);
    }
  }, [loadFiles, toast]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    multiple: true,
    disabled: uploading,
  });

  const handleReprocess = async () => {
    if (!selectedId) return;
    try {
      const updated = await reprocessFileArtifact(selectedId);
      setFiles((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      const [markdownResponse, summaryResponse] = await Promise.all([
        getFileMarkdown(selectedId),
        getFileSummary(selectedId),
      ]);
      setMarkdown(markdownResponse.markdown || '');
      setSummary(summaryResponse.summary || '');
      toast({ title: 'File reprocessed', status: 'success' });
    } catch (err) {
      toast({ title: 'Reprocess failed', description: err.message, status: 'error' });
    }
  };

  const handleDelete = async () => {
    if (!selectedId) return;
    try {
      await deleteFileArtifact(selectedId);
      const remaining = files.filter((item) => item.id !== selectedId);
      setFiles(remaining);
      setSelectedId(remaining[0]?.id || '');
      toast({ title: 'File deleted', status: 'success' });
    } catch (err) {
      toast({ title: 'Delete failed', description: err.message, status: 'error' });
    }
  };

  const handleAnalyze = async () => {
    if (!selectedId) return;
    setAnalyzing(true);
    try {
      const response = await analyzeFileArtifact(selectedId);
      setAnalysis(response.analysis || 'No analysis returned.');
      toast({ title: 'AI analysis complete', status: 'success' });
    } catch (err) {
      setAnalysis(`Analysis unavailable: ${err.message}`);
      toast({ title: 'AI analysis unavailable', description: err.message, status: 'warning' });
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <Box pt={{ base: '130px', md: '80px', xl: '80px' }} maxW="1280px" mx="auto">
      <Flex justify="space-between" align={{ base: 'start', md: 'center' }} direction={{ base: 'column', md: 'row' }} gap={4} mb={6}>
        <Box>
          <Heading size="lg" fontWeight="900" letterSpacing="-0.04em">File Intelligence</Heading>
          <Text fontSize="sm" color={muted} mt={1}>Upload evidence, convert it to safe Markdown, and stage summaries for later agent memory.</Text>
        </Box>
        <Badge colorScheme="purple" borderRadius="full" px={4} py={2}>Phase 1 · Local Processing</Badge>
      </Flex>

      {error ? <Alert status="error" borderRadius="16px" mb={5}><AlertIcon />{error}</Alert> : null}

      <SimpleGrid columns={{ base: 1, xl: 3 }} gap={5}>
        <VStack align="stretch" spacing={5}>
          <CardBox>
            <Flex
              {...getRootProps()}
              minH="190px"
              border="2px dashed"
              borderColor={isDragActive ? 'brand.400' : borderColor}
              bg={isDragActive ? 'brand.50' : panelBg}
              borderRadius="20px"
              align="center"
              justify="center"
              textAlign="center"
              cursor={uploading ? 'not-allowed' : 'pointer'}
              p={6}
            >
              <input {...getInputProps()} />
              <VStack spacing={3}>
                <Box fontSize="42px" color="brand.400"><MdUploadFile /></Box>
                <Text fontWeight="900">{isDragActive ? 'Drop files to process' : 'Drag files here or click to upload'}</Text>
                <Text fontSize="sm" color={muted}>PDF, DOCX, TXT, MD, CSV, JSON, XML, HTML, and source files.</Text>
                {uploading ? <Progress value={progress} w="100%" colorScheme="brand" borderRadius="full" /> : null}
              </VStack>
            </Flex>
          </CardBox>

          <CardBox>
            <HStack justify="space-between" mb={4}>
              <Heading size="sm">Uploaded Files</Heading>
              {loading ? <Spinner size="sm" /> : <Badge>{files.length}</Badge>}
            </HStack>
            {files.length === 0 && !loading ? (
              <EmptyState title="No files yet" text="Upload controlled lab evidence or reports to begin document intelligence." />
            ) : (
              <VStack align="stretch" spacing={3} maxH="520px" overflowY="auto">
                {files.map((item) => (
                  <Box
                    key={item.id}
                    p={4}
                    border="1px solid"
                    borderColor={item.id === selectedId ? 'brand.400' : borderColor}
                    borderRadius="18px"
                    bg={item.id === selectedId ? panelBg : 'transparent'}
                    cursor="pointer"
                    onClick={() => setSelectedId(item.id)}
                  >
                    <HStack justify="space-between" align="start">
                      <HStack align="start">
                        <Box color="brand.400" mt={1}><MdAttachFile /></Box>
                        <Box>
                          <Text fontWeight="800" noOfLines={1}>{item.original_filename}</Text>
                          <Text fontSize="xs" color={muted}>{bytes(item.size_bytes)} · {item.extension}</Text>
                        </Box>
                      </HStack>
                      <Badge colorScheme={item.status === 'ready' ? 'green' : 'yellow'}>{item.status}</Badge>
                    </HStack>
                  </Box>
                ))}
              </VStack>
            )}
          </CardBox>
        </VStack>

        <Box gridColumn={{ base: 'span 1', xl: 'span 2' }}>
          {!selectedFile ? (
            <CardBox minH="520px"><EmptyState title="Select a file" text="Markdown and summaries appear here after upload." /></CardBox>
          ) : (
            <VStack align="stretch" spacing={5}>
              <CardBox>
                <Flex justify="space-between" align={{ base: 'start', md: 'center' }} direction={{ base: 'column', md: 'row' }} gap={4}>
                  <Box>
                    <Heading size="md" fontWeight="900">{selectedFile.original_filename}</Heading>
                    <Text fontSize="sm" color={muted} mt={1}>{selectedFile.sha256}</Text>
                  </Box>
                  <HStack>
                    <Button colorScheme="brand" size="sm" borderRadius="14px" onClick={handleAnalyze} isLoading={analyzing}>Analyze with AI</Button>
                    <Button leftIcon={<MdRefresh />} size="sm" borderRadius="14px" onClick={handleReprocess}>Reprocess</Button>
                    <Button leftIcon={<MdDelete />} size="sm" colorScheme="red" variant="outline" borderRadius="14px" onClick={handleDelete}>Delete</Button>
                  </HStack>
                </Flex>
                <SimpleGrid columns={{ base: 1, md: 3 }} gap={4} mt={5}>
                  <Stat><StatLabel>Size</StatLabel><StatNumber fontSize="lg">{bytes(selectedFile.size_bytes)}</StatNumber></Stat>
                  <Stat><StatLabel>Words</StatLabel><StatNumber fontSize="lg">{selectedFile.metadata?.word_count || 0}</StatNumber></Stat>
                  <Stat><StatLabel>Vector Status</StatLabel><StatNumber fontSize="sm">{selectedFile.metadata?.vector_index_status || 'pending'}</StatNumber></Stat>
                </SimpleGrid>
              </CardBox>

              <SimpleGrid columns={{ base: 1, lg: 2 }} gap={5}>
                <CardBox minH="420px">
                  <Heading size="sm" mb={4}>Summary</Heading>
                  <Text whiteSpace="pre-wrap" fontSize="sm" color={muted} lineHeight="1.8">{summary || 'No summary available.'}</Text>
                  {analysis ? (
                    <Box mt={5} p={4} borderRadius="16px" bg={panelBg} border="1px solid" borderColor={borderColor}>
                      <Heading size="xs" mb={3}>AI Analysis</Heading>
                      <Text whiteSpace="pre-wrap" fontSize="sm" color={muted} lineHeight="1.8">{analysis}</Text>
                    </Box>
                  ) : null}
                </CardBox>
                <CardBox minH="420px">
                  <Heading size="sm" mb={4}>Markdown Viewer</Heading>
                  <Code
                    as="pre"
                    display="block"
                    whiteSpace="pre-wrap"
                    overflowX="auto"
                    maxH="520px"
                    p={4}
                    borderRadius="16px"
                    bg={codeBg}
                    color="green.200"
                    fontSize="xs"
                  >
                    {markdown || 'No markdown available.'}
                  </Code>
                </CardBox>
              </SimpleGrid>
            </VStack>
          )}
        </Box>
      </SimpleGrid>
    </Box>
  );
}
