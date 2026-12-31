package com.clonia.ai.billing

import android.app.Activity
import android.content.Context
import com.android.billingclient.api.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * Integración oficial Google Play Billing v7.1.1 (Fase 6 - Sección 26).
 * Nunca valida compras únicamente en el cliente: envía purchaseToken al servidor FastAPI
 * (/api/v1/billing/subscribe o /api/v1/billing/buy-credits) antes de habilitar cuotas.
 */
class CloniaPlayBillingManager(
    context: Context,
    private val onServerVerifyRequired: (productId: String, purchaseToken: String) -> Unit
) : PurchasesUpdatedListener {

    private val _connectionReady = MutableStateFlow(false)
    val connectionReady: StateFlow<Boolean> = _connectionReady

    private val billingClient: BillingClient = BillingClient.newBuilder(context)
        .setListener(this)
        .enablePendingPurchases(
            PendingPurchasesParams.newBuilder().enableOneTimeProducts().build()
        )
        .build()

    fun startConnection() {
        billingClient.startConnection(object : BillingClientStateListener {
            override fun onBillingSetupFinished(result: BillingResult) {
                _connectionReady.value = (result.responseCode == BillingClient.BillingResponseCode.OK)
            }
            override fun onBillingServiceDisconnected() {
                _connectionReady.value = false
            }
        })
    }

    override fun onPurchasesUpdated(result: BillingResult, purchases: MutableList<Purchase>?) {
        if (result.responseCode == BillingClient.BillingResponseCode.OK && purchases != null) {
            for (purchase in purchases) {
                if (purchase.purchaseState == Purchase.PurchaseState.PURCHASED) {
                    val productId = purchase.products.firstOrNull() ?: continue
                    onServerVerifyRequired(productId, purchase.purchaseToken)
                }
            }
        }
    }

    fun restorePurchases() {
        val params = QueryPurchasesParams.newBuilder()
            .setProductType(BillingClient.ProductType.SUBS)
            .build()
        billingClient.queryPurchasesAsync(params) { result, purchases ->
            if (result.responseCode == BillingClient.BillingResponseCode.OK) {
                purchases.forEach { p ->
                    val prod = p.products.firstOrNull() ?: return@forEach
                    onServerVerifyRequired(prod, p.purchaseToken)
                }
            }
        }
    }

    fun launchSubscriptionFlow(activity: Activity, productDetails: ProductDetails, offerToken: String) {
        val flowParams = BillingFlowParams.newBuilder()
            .setProductDetailsParamsList(
                listOf(
                    BillingFlowParams.ProductDetailsParams.newBuilder()
                        .setProductDetails(productDetails)
                        .setOfferToken(offerToken)
                        .build()
                )
            )
            .build()
        billingClient.launchBillingFlow(activity, flowParams)
    }
}
