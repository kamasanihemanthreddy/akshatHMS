import { useEffect, useState } from "react";
import { Box, Grid, Card, CardHeader, CardContent, CardActions,
    Button, Typography,Dialog, DialogTitle, DialogContent, DialogActions,
    Divider, IconButton
  } from '@mui/material'
import AddIcon from '@mui/icons-material/Add'
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import { DataGrid } from "@mui/x-data-grid";
import {useAuth} from '../auth/authContext'
import { getUserRole, createUserRole, editUserRole, deleteUserRole } from "../api/users/apiUser";
import UserRoleCreateUpdate from "./UserRoleCreateEdit";
import { ToastAlert } from "../components/ToastAlert";

function UserRole({}){
    const { hasPermission } = useAuth()
    const [page, setPage] = useState(0)
    const [pageSize, setPageSize]=useState(10)
    const [dataRows, setDataRows] = useState({result:[], total_count:0})
    const [success, setSuccessMessage] = useState(null)
    const [error, setErrorMessage] = useState(null)
    const [loading, setLoading] = useState(false)
    const [formMode, setFormMode] = useState(null);
    const [editUserRoleDetails, setEditUserRoleDetails] = useState(null)
    const [deleteRow, setDeleteRow] = useState(null)
    const [openDialog, setOpenDialog] = useState(false)

    const handleEdit=(row)=>{
        setEditUserRoleDetails({role_id:row.role_id, user_id:row.user_id, id:row.id})
        setFormMode('edit')
    }
    const handleDeleteConfirmation = (row)=>{
        setDeleteRow(row)
        setOpenDialog(true)
    }
    const handleDelete = async ()=>{
         await deleteUserRole(deleteRow.id).then(response =>{
            setSuccessMessage('Role Permission deleted successfully');
            fetchUserRoleDetails(); // refresh table
        }).catch (error => {
            setErrorMessage(error.response?.data?.error || 'Failed to delete role');
            })
            setOpenDialog(false);
    }
    const handleFormSubmit = async (data)=>{
        const isEdit = formMode==='edit'
        try{
            const response = isEdit
            ? await editUserRole(editUserRoleDetails.id, data)
            : await createUserRole(data);
            const resData = response.data;
            
            if (resData.success) {
            setSuccessMessage(resData.success);
            setErrorMessage(null);
            setFormMode(null);
            setEditUserRoleDetails(null);
            fetchUserRoleDetails(); // Refresh the table
            } else {
            setErrorMessage(resData.error || 'Something went wrong');
            setSuccessMessage(null);
            setEditUserRoleDetails(null);
            setFormMode(null);
            fetchUserRoleDetails();
            }
           
        }catch(error){
            console.error(error);
            const fallback = isEdit ? 'Failed to update User Role ' : 'Failed to create User Role';
            setErrorMessage(error?.response?.data?.error || fallback);
            setSuccessMessage(null);
        }
    }
    const fetchUserRoleDetails = async ()=>{
        setLoading(true)
        await getUserRole({page:page+1,per_page:pageSize}).then(response =>{
            if(response.status === 200){
                setDataRows(response.data)
            }
        }).catch(err =>{
            setErrorMessage(err)

        }).finally(()=>{
            setLoading(false)
        })
    }
    const resetFormState = () => {
    setFormMode(null);
    setEditUserRoleDetails(null);
    setErrorMessage('');
    setSuccessMessage('');
    };

    useEffect(()=>{
        fetchUserRoleDetails()
    },[page,pageSize])

    return(
        <>
             <Dialog open={openDialog} onClose={() => setOpenDialog(false)}>
                <DialogTitle>Confirm Deletion</DialogTitle>
                <DialogContent>
                <Typography>Are you sure you want to delete this item?</Typography>
                </DialogContent>
                <DialogActions>
                <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
                <Button onClick={handleDelete} color="error" variant="contained">
                    Delete
                </Button>
                </DialogActions>
            </Dialog>
        
            {formMode? (
                <UserRoleCreateUpdate 
                onCancel={ resetFormState }
                onSubmit={handleFormSubmit}
                defaultData={formMode==='edit'?editUserRoleDetails:null}
                />
            ):(
                <Box width={"100%"} >
                    <Card>
                        <CardHeader title="User Role " action={
                    <Button
                        startIcon={<AddIcon />}
                        variant="contained"
                        color="primary"
                        onClick={() => setFormMode('create')}
                    >
                        Add Role to User
                    </Button>
                    }
                    sx={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    paddingRight: 2,
                    }}/>
                        <Divider sx={{mt:2,mb:2}}/>
                            <CardContent >
                                <DataGrid 
                                loading={loading}
                                rows={dataRows.result || []}
                                rowCount={dataRows.total_count || 0}
                                pagination
                                paginationMode="server"
                                paginationModel={{page, pageSize}}
                                onPaginationModelChange={(model)=>{
                                setPage(model.page)
                                setPageSize(model.pageSize) 
                                }}
                                getRowId={(row)=> row.id}
                                columns={[
                                 {field:'username', headerName:'Username', flex:2},
                                 {field:'role_name', headerName:"Role Name", flex:2},
                                 {field:'action', headerName:"Action", sort:false, flex:2,
                                    renderCell:(params)=>(
                                        <>
                                        {hasPermission('userrole_permission', 'edit') && (
                                            <IconButton onClick={() => handleEdit(params.row)} sx={{ mr: 1 }}>
                                            <EditIcon color="primary" />
                                            </IconButton>
                                        )}
                                        {hasPermission('userrole_permission', 'delete') && (
                                            <IconButton onClick={() => handleDeleteConfirmation(params.row)}>
                                            <DeleteIcon color="error" />
                                            </IconButton>
                                        )}
                                        </>
                                    )
                                 }   
                                ]}
                                />
                            </CardContent>
                    </Card>
                     {error && (
                        <ToastAlert
                            msg={error}
                            p_open={true}
                            p_vertical="top"
                            p_horizontal="right"
                            hideduration={6000}
                            p_severity={'error'}
                        />
                    )}
                    {success && (
                        <ToastAlert
                            msg={success}
                            p_open={true}
                            p_vertical="top"
                            p_horizontal="right"
                            hideduration={6000}
                            p_severity={'success'}
                        />
                    )}
                </Box>
            )}
        
        </>
    );
}

export default UserRole;