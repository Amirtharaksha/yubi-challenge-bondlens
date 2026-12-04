
import axios from 'axios'

import type {
  HealthResponse,
  MetadataResponse,
  BondSearchResponse,
  ValuationRequest,
  ValuationResponse,
} from '../types/api'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json',
  },
})

export async function getHealth() {
  const response =
    await api.get<HealthResponse>('/health')

  return response.data
}

export async function getMetadata() {
  const response =
    await api.get<MetadataResponse>('/metadata')

  return response.data
}

export async function searchBonds(
  search = '',
  limit = 100,
) {
  const response =
    await api.get<BondSearchResponse>('/bonds', {
      params: {
        search,
        limit,
      },
    })

  return response.data
}

export async function valueBond(
  request: ValuationRequest,
) {
  const response =
    await api.post<ValuationResponse>(
      '/valuation',
      request,
    )

  return response.data
}

export function getApiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (!error.response) {
      return 'Unable to connect to the valuation engine.'
    }

    if (error.response.status === 503) {
      return 'The valuation engine is busy. Please try again.'
    }

    if (error.response.status === 422) {
      return 'Please verify the valuation input parameters.'
    }

    if (error.response.status >= 500) {
      return 'An internal valuation engine error occurred.'
    }

    const detail = error.response.data?.detail

    if (typeof detail === 'string') {
      return detail
    }
  }

  if (error instanceof Error) {
    return error.message
  }

  return 'An unexpected error occurred.'
}

export default api
