
import api from './client'
import type { HealthResponse } from '../types/api'

export interface HealthMeasurement {
  health: HealthResponse
  latency_ms: number
  timestamp: string
}

export async function measureHealth():
  Promise<HealthMeasurement> {

  const start = performance.now()

  const response = await api.get<HealthResponse>(
    '/health',
    {
      timeout: 5000,
    },
  )

  const latency = performance.now() - start

  return {
    health: response.data,
    latency_ms: latency,
    timestamp: new Date().toISOString(),
  }
}
