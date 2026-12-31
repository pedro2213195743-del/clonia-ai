package com.clonia.ai.di

import android.content.Context
import androidx.room.Room
import com.clonia.ai.BuildConfig
import com.clonia.ai.data.local.CloniaOfflineDatabase
import com.clonia.ai.data.local.SecureTokenStorage
import com.clonia.ai.data.remote.CloniaApiService
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object AppModule {

    @Provides
    @Singleton
    fun provideSecureTokenStorage(@ApplicationContext context: Context): SecureTokenStorage =
        SecureTokenStorage(context)

    @Provides
    @Singleton
    fun provideOkHttpClient(tokenStorage: SecureTokenStorage): OkHttpClient =
        OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                val token = tokenStorage.getAccessToken()
                val reqBuilder = chain.request().newBuilder()
                if (!token.isNullOrBlank()) {
                    reqBuilder.addHeader("Authorization", "Bearer $token")
                }
                chain.proceed(reqBuilder.build())
            }
            .build()

    @Provides
    @Singleton
    fun provideCloniaApiService(okHttpClient: OkHttpClient): CloniaApiService =
        Retrofit.Builder()
            .baseUrl(BuildConfig.CLONIA_API_BASE_URL)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(CloniaApiService::class.java)

    @Provides
    @Singleton
    fun provideOfflineDatabase(@ApplicationContext context: Context): CloniaOfflineDatabase =
        Room.databaseBuilder(context, CloniaOfflineDatabase::class.java, "clonia_offline_v3.db")
            .fallbackToDestructiveMigration()
            .build()
}
