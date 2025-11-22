import { useEffect, useState } from "react";
import { Box, Card, CardActions, CardContent, Typography, Grid, CardHeader, Divider, Button,
    DialogTitle,DialogActions, IconButton,Dialog, DialogContent } from "@mui/material";
import { DataGrid } from "@mui/x-data-grid";
import {useAuth} from '../auth/authContext'
import AddIcon from '@mui/icons-material/Add'
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import { ToastAlert } from "../components/ToastAlert";
import { createPermission, getPermission, editPermission, deletePermission } from '../api/users/apiUser'
import PermissionForm from "./PermissionCreateEdit";

function Permissions({}){
    const {hasPermission} = useAuth()
    const [loading, setLoading] = useState(false)
    const [datarows, setRows ] = useState({result:[],total_count:0})
    const [error, setErrorMessage] = useState('')
    const [success, setSuccessMessage] = useState('')
    const [formMode, setFormMode] = useState(null); // 'create' | 'edit'
    const [page, setPage] = useState(0)
    const [pageSize, setPageSize] = useState(10)
    const [deleteRow, setDeleteRow] = useState(null);
    const [editPermissionDetails, setEditingPermissionDetails] =useState(null)
    const [openDialog, setOpenDialog] = useState(false);

    const handleEdit = (row) => {
        setEditingPermissionDetails(row);
        setFormMode('edit');
    };
       const handleFormSubmit = async (data) => {
        const isEdit = formMode === 'edit';
        try {
            const response = isEdit
            ? await editPermission(editPermissionDetails.id, data)
            : await createPermission(data);

            const resData = response.data;

            if (resData.success) {
            setSuccessMessage(resData.success);
            setErrorMessage(null);
            setFormMode(null);
            setEditingPermissionDetails(null);
            fetchPermissionData(); // Refresh the table
            } else {
            setErrorMessage(resData.error || 'Something went wrong');
            setSuccessMessage(null);
            setEditingPermissionDetails(null);
            }
        } catch (error) {
            console.error(error);
            const fallback = isEdit ? 'Failed to update permission' : 'Failed to create permission';
            setErrorMessage(error?.response?.data?.error || fallback);
            setSuccessMessage(null);
        }
        };


    const fetchPermissionData = async  () =>{
        setLoading(true)
        await getPermission({ page: page+1, per_page: pageSize}).then(response=>{
            if (response.status === 200){
                setRows(response.data) 
            }
        }).catch(err =>{
            setErrorMessage(err)

        }).finally(()=>{
            setLoading(false)
        })

    }
    const resetFormState = () => {
    setFormMode(null);
    setEditingPermissionDetails(null);
    setErrorMessage('');
    setSuccessMessage('');
    };
    useEffect(()=>{
        fetchPermissionData()
    },[page,pageSize])
    const handleDeleteConfirmation = (row) => {
        setDeleteRow(row);
        setOpenDialog(true);
      };
     const handleDelete = async () => {
            await deletePermission(deleteRow.id).then(response =>{
                setSuccessMessage('Patient deleted successfully');
                fetchPermissionData(); // refresh table
            }).catch (error => {
                setErrorMessage(error.response?.data?.error || 'Failed to delete role');
              })
              setOpenDialog(false);
            }
    return (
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
        
            {formMode ? (
            <PermissionForm
                onCancel={resetFormState}
                onSubmit={handleFormSubmit}
                defaultData={formMode === 'edit' ? editPermissionDetails : null}
            />
            ) : (
            <Box sx={{ width: '100%', maxWidth: { sm: '100%', md: '100%', lg: "100%" }, overflow: 'auto' }}>
                <Card>
                <CardHeader
                    title="Application Permissions"
                    action={
                    <Button
                        startIcon={<AddIcon />}
                        variant="contained"
                        color="primary"
                        onClick={() => setFormMode('create')}
                    >
                        Add New Permission
                    </Button>
                    }
                    sx={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    paddingRight: 2,
                    }}
                />
                <Divider sx={{ mt: 2, mb: 2 }} />
                <CardContent>
                    <DataGrid
                    rows={datarows.result}
                    columns={[
                        { field: 'page', headerName: 'Page Name', flex: 3 },
                        { field: 'action', headerName: 'Permission Name', flex: 3 },
                        {
                        field: 'actions',
                        headerName: 'Actions',
                        flex: 3,
                        sortable: false,
                        renderCell: (params) => (
                            <>
                            {hasPermission('permission', 'edit') && (
                                <IconButton onClick={() => handleEdit(params.row)} sx={{ mr: 1 }}>
                                <EditIcon color="primary" />
                                </IconButton>
                            )}
                            {hasPermission('permission', 'delete') && (
                                <IconButton onClick={() => handleDeleteConfirmation(params.row)}>
                                <DeleteIcon color="error" />
                                </IconButton>
                            )}
                            </>
                        ),
                        },
                    ]}
                    getRowId={(row) => row.id}
                    loading={loading}
                    pageSizeOptions={[10, 25, 50, 100, 150, 200, 250]}
                    paginationModel={{ page, pageSize }}
                    pagination
                    rowCount={datarows.total_count}
                    paginationMode="server"
                    onPaginationModelChange={(model) => {
                        setPage(model.page);
                        setPageSize(model.pageSize);
                    }}
                    columnVisibilityModel={{ id: false }}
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

export default Permissions;