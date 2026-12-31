package com.clonia.ai.data.remote

import retrofit2.http.*

data class ApiChatRequest(
    val clone_id: String,
    val message: String,
    val contact_id: String? = null,
    val conversation_id: String? = null,
    val idempotency_key: String? = null
)

data class ApiChatResponse(
    val conversation_id: String,
    val clone_message_id: String?,
    val status: String,
    val reply: String?,
    val cited_document_ids: List<String> = emptyList(),
    val transfer_to_human: Boolean = false
)

data class ApiTrainingLabRequest(
    val clone_id: String,
    val scenario_code: String
)

data class ApiEvaluationScores(
    val precision: Int,
    val clarity: Int,
    val empathy: Int,
    val policy_compliance: Int,
    val commercial_quality: Int,
    val owner_style_coherence: Int,
    val overall_score: Double
)

data class ApiTrainingLabResponse(
    val scenario_code: String,
    val customer_prompt: String,
    val clone_simulated_reply: String,
    val evaluation_scores: ApiEvaluationScores
)

data class ApiApprovalDecisionRequest(
    val decision: String,
    val modified_discount_pct: String? = null,
    val decision_notes: String? = null
)

data class ApiOrderConversionResponse(
    val order_id: String,
    val order_number: String,
    val total_amount: String,
    val currency: String,
    val low_stock_alerts_triggered: List<String>
)

interface CloniaApiService {
    @POST("chat/message")
    suspend fun sendMessage(@Body req: ApiChatRequest): ApiChatResponse

    @POST("training-lab/evaluate")
    suspend fun evaluateCloneInLab(@Body req: ApiTrainingLabRequest): ApiTrainingLabResponse

    @POST("approvals/{approvalId}/decide")
    suspend fun decideApproval(
        @Path("approvalId") approvalId: String,
        @Body req: ApiApprovalDecisionRequest
    ): Map<String, Any?>

    @POST("quotes/{quoteId}/duplicate")
    suspend fun duplicateQuote(@Path("quoteId") quoteId: String): Map<String, Any?>

    @POST("quotes/{quoteId}/convert-to-order")
    suspend fun convertQuoteToOrder(@Path("quoteId") quoteId: String): ApiOrderConversionResponse

    @POST("autonomy/emergency-stop")
    suspend fun triggerEmergencyStop(): Map<String, Any?>
}
