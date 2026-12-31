export type AdminRole =
  | "SUPERADMIN"
  | "ADMIN"
  | "SOPORTE"
  | "FINANZAS"
  | "OPERADOR"
  | "USUARIO";

export interface RoleCapabilities {
  canManagePlansAndPricing: boolean;
  canViewFinancialsAndMRR: boolean;
  canManageAIProvidersAndQuotas: boolean;
  canHandleSupportTickets: boolean;
  canAccessPrivateUserChatsOrVoices: false; // Principio inquebrantable de privacidad por diseño
}

export const ROLE_MATRIX: Record<AdminRole, RoleCapabilities> = {
  SUPERADMIN: {
    canManagePlansAndPricing: true,
    canViewFinancialsAndMRR: true,
    canManageAIProvidersAndQuotas: true,
    canHandleSupportTickets: true,
    canAccessPrivateUserChatsOrVoices: false,
  },
  ADMIN: {
    canManagePlansAndPricing: false,
    canViewFinancialsAndMRR: true,
    canManageAIProvidersAndQuotas: true,
    canHandleSupportTickets: true,
    canAccessPrivateUserChatsOrVoices: false,
  },
  FINANZAS: {
    canManagePlansAndPricing: true,
    canViewFinancialsAndMRR: true,
    canManageAIProvidersAndQuotas: false,
    canHandleSupportTickets: false,
    canAccessPrivateUserChatsOrVoices: false,
  },
  SOPORTE: {
    canManagePlansAndPricing: false,
    canViewFinancialsAndMRR: false,
    canManageAIProvidersAndQuotas: false,
    canHandleSupportTickets: true,
    canAccessPrivateUserChatsOrVoices: false,
  },
  OPERADOR: {
    canManagePlansAndPricing: false,
    canViewFinancialsAndMRR: false,
    canManageAIProvidersAndQuotas: true,
    canHandleSupportTickets: true,
    canAccessPrivateUserChatsOrVoices: false,
  },
  USUARIO: {
    canManagePlansAndPricing: false,
    canViewFinancialsAndMRR: false,
    canManageAIProvidersAndQuotas: false,
    canHandleSupportTickets: false,
    canAccessPrivateUserChatsOrVoices: false,
  },
};
