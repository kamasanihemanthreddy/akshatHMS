
import axiosInstance from '../../auth/axiosInstance';

export const loginUser = (data) => axiosInstance.post(`/api/login/`,data)
export const getUserDetails = () => axiosInstance.get(`/api/user/`)
export const getRoles = (params) => axiosInstance.get(`/api/role/`,{params:params})
export const createRole = (data) => axiosInstance.post('/api/role', data);
export const updateRole = (id, data) => axiosInstance.put(`/api/role/${id}`, data);
export const deleteRole = (id) => axiosInstance.delete(`/api/role/${id}`);
export const getPatientDetails = (params) => axiosInstance.get(`api/patients/list`,{params:params})
export const createPatient = (data) => axiosInstance.post(`/api/patient`,data)
export const editPatient = (id,data) => axiosInstance.put(`/api/patient/${id}`,data)
export const deletePatient=(id) => axiosInstance.delete(`/api/patient/${id}`)
export const getPatientSearch =(value) => axiosInstance.get(`/api/patients/search?q=${value}`)
export const getDoctorSearch =(value) => axiosInstance.get(`/api/doctor-department/search?q=${value}`)
export const bookAppointment=(data)=>axiosInstance.post('/api/bookappointment',data)
export const dashboardData=()=>axiosInstance.get('/api/dashboard')
export const getAppointmentData=(params)=>axiosInstance.get('/api/booking',{params:params})
export const getAvailableSlots=(params)=> axiosInstance.get('/api/available-slots',{params:params})
export const getPermission=(params)=>axiosInstance.get('/api/permission',{params:params})
export const editPermission=(id,data)=>axiosInstance.put(`/api/permission/${id}`,data)
export const createPermission=(data)=>axiosInstance.post('/api/permission',data)
export const deletePermission=(id)=>axiosInstance.delete(`/api/permission/${id}`)
export const getRolePermissionData=(params)=>axiosInstance.get(`/api/role/permission`,{params:params})
export const createRolePermission=(data)=>axiosInstance.post(`/api/role/permission`,data)
export const editRolePermission=(id,data)=>axiosInstance.put(`/api/role/permission/${id}`,data)
export const deleteRolePermission=(id)=>axiosInstance.delete(`/api/role/permission/${id}`)
export const getAllRoles=()=>axiosInstance.get(`/api/role`)
export const getAllPermissions=()=>axiosInstance.get(`/api/permission`)
export const getAllUsers=()=>axiosInstance.get('/api/allusers')
export const getUserRole=(params)=>axiosInstance.get('/api/user/role/list',{params:params})
export const createUserRole=(data)=>axiosInstance.post('/api/user/role',data)
export const editUserRole=(id,data)=>axiosInstance.put(`/api/user/role/${id}`,data)
export const deleteUserRole=(id)=>axiosInstance.delete(`/api/user/role/${id}`)