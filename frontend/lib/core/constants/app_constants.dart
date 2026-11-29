// Core constants for VidyuthVaani
class AppConstants {
  AppConstants._();

  static const String appName = 'VidyuthVaani';
  static const String appTagline =
      'Smart Electricity Services for Every Citizen';

  // Production Vercel backend URL
  static const String prodBaseUrl = 'https://vidyut-vaani-oquw.vercel.app/api';

  // Backend base URL — defaults to production Vercel deployment
  static String get baseUrl => prodBaseUrl;

  // Secure storage keys
  static const String accessTokenKey = 'vv_access_token';
  static const String refreshTokenKey = 'vv_refresh_token';
  static const String userDataKey = 'vv_user_data';

  // Route names
  static const String routeLogin = '/login';
  static const String routeRegister = '/register';
  static const String routeForgotPassword = '/forgot-password';
  static const String routeCitizenDashboard = '/citizen/dashboard';
  static const String routeAdminDashboard = '/admin/dashboard';
  static const String routeOperatorDashboard = '/operator/dashboard';
  static const String routeSplash = '/';

  // Roles
  static const String roleCitizen = 'citizen';
  static const String roleAdmin = 'admin';
  static const String roleOperator = 'operator';
}
