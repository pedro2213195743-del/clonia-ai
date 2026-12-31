package com.clonia.ai.ui.viewmodel

import androidx.lifecycle.ViewModel
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import javax.inject.Inject

data class CrmContactCard(
    val id: String,
    val fullName: String,
    val channel: String,
    val stage: String,
    val within24hWindow: Boolean,
    val optedOut: Boolean = false
)

data class CloniaUiState(
    val emergencyStopped: Boolean = false,
    val crmContacts: List<CrmContactCard> = emptyList(),
    val lastLabOverallScore: Double? = null
)

@HiltViewModel
class CloniaMainViewModel @Inject constructor() : ViewModel() {
    private val _uiState = MutableStateFlow(CloniaUiState())
    val uiState: StateFlow<CloniaUiState> = _uiState.asStateFlow()

    fun moveContactToStage(contactId: String, newStage: String) {
        _uiState.update { current ->
            current.copy(
                crmContacts = current.crmContacts.map {
                    if (it.id == contactId) it.copy(stage = newStage) else it
                }
            )
        }
    }

    fun setEmergencyStop(active: Boolean) {
        _uiState.update { it.copy(emergencyStopped = active) }
    }
}
